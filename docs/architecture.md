# Architecture

## Layout

    main/                 the App Engine app (deployed as is)
      main.py             Flask app, blueprints, the /old/ dispatch
      app.yaml cron.yaml index.yaml
      config.py           constants; runtime settings live in model.Config
      model/              datastore models (User, Match, Day, Elo, Config, ...)
      control/            views, one module per area (player, match, h2h, ...)
      api/v1/             JSON API (admin exports under /api/v1/admin/)
      templates/          Jinja templates; bit/ = shared partials, macro/ = macros
      static/src/         CSS (style/) and TypeScript (script/)
      static/dist/        built assets (git-ignored)
      i18n.py             Greek/English strings, dates and numbers
      rating.py           Elo maths, no App Engine imports
      task.py             deferred tasks: day-by-day Elo, rank, mail
      push.py             phone notifications (Web Push) for challenges and matches
      slams.py slam_store.py slam_notify.py   Slam tournaments (see below)
      slam_race.py        the Race to the Poures Finals: a year's points
      match_cache.py      all matches cached in memory + memcache
      records.py achievements.py h2h_stats.py history.py review.py
      og_image.py og_scenes.py og/   share images drawn with Pillow at request time
      match_story.py      the tall picture of a match for an Instagram story
      old/                the 2023 site, read-only, served at /old/
      chess/ chess_club.py  chess.com games snapshot for /clubs/chess/
      poker_club.py       the Poker coming soon page and who may see it
      meetings.py         a club's meetings, for its members only (the Agents)
      mentors.py          the mentor of the Poures, for life, set in code
    tests/                unittest files, *_test.py
    vite.config.js        asset build (main/static/src -> main/static/dist)
    run.py devserver.py   local tools and server

## Front end

One Vite entry, `main/static/src/main.ts`, built to hashed files in
`main/static/dist/` (`pnpm build`); templates link them with `asset()`.

- **Styles** (`style/style.css`): plain CSS with nesting, custom properties
  and custom media (`@media (--phone)`), lowered by Lightning CSS for
  Safari/iOS 16.2+. `open-color.css` has the palette, `base/` our base
  (what the site uses of Bootstrap 3 + Cosmo), then one file per area.
- **Scripts** (`script/`): strict TypeScript ES modules. `common/` has the
  DOM helpers (`dom.ts`), the dropdown/collapse/alert behaviour
  (`bootstrap.ts`), page lifetime (`page.ts`) and htmx (`nav.ts`); `site/`
  has one module per feature, started from `site/app.ts`.
- **Pages** load once: the bundle runs in `<head>`, and every link and form
  becomes a background request that swaps the body, with a short View
  Transition crossfade. `initApp()` runs once per visit, `initPage()` for
  every page; timers and window/document listeners started by a page go
  through `every()`, `later()` and `pageSignal()` so they stop when it is
  left. Links and forms that need a real load (sign-in, downloads, photo
  uploads, the poker table) carry `hx-boost="false"`.
- **Moving between pages** is `common/nav.ts`. Forms go through htmx
  (`<body hx-boost>`). Links are ours: `visit()` fetches the page and hands
  it to `htmx.swap()`. Three things make it quick:
  - a page is fetched ahead, when a link is pointed at (65 ms) or touched,
    so it's usually there when the click lands;
  - the last dozen pages are kept in memory as the server sent them. Back
    and forward show that copy at once (up to 5 minutes old), with no fade,
    at the scroll position the page was left at. A link uses a copy up to
    10 seconds old;
  - scroll positions are kept per address (also across a full reload, in
    `sessionStorage`); `history.scrollRestoration` is `manual`;
  - the first photos of a fetched page are asked for with it, so they don't
    pop in after the page shows.

  The page's `<html>` classes (`html_class`) change in the same step as the
  `<body>`, never before: the fade starts with a picture of the old page,
  and the old page is styled by its own classes. The old page is taken out
  in one go before htmx swaps (htmx would send an event per element).

  Any save drops the kept pages: a form that isn't a GET, or a script's own
  `fetch()` with another method. That only works because a GET never
  changes anything (see [conventions.md](conventions.md)).
- **The homepage's matches** (`site/matches.ts`): the first batch comes with
  the page and all the others are added under it once you scroll near its end,
  from the same page with `?all=1`. The address becomes that one too, so back
  and reload find the whole list at the same scroll position. A batch never
  cuts a day in two (`match_batches()` in `control/welcome.py`).
- **Live pages** (the Slam draw room, poker nights) poll the server every
  few seconds and swap their own part.
- The service worker (`templates/sw.js`, served at `/sw.js`) caches
  `/p/...` files and shows an offline page.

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

The K factor, the starting Elo, the active days and the edit days are fixed
in `main/config.py` (`K_FACTOR`, `START_ELO`, `ACTIVE_DAYS`, `EDIT_DAYS`),
not admin settings. K is 32, the classic value of chess Elo and the same as
our chess and poker. The rules page calls our
version PourElo (classic Elo, every set counts, a day is rated at once);
every other page just says Elo.

Tennis, chess and poker each keep their own Elo and none knows about the
others. `club_elo.py` puts a member's three side by side: in each club's
tag on their page (`bit/user_tags.html`) and, when they moved from their
starting value, on the picture of their page (`control/og.py`).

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
- Joining is one tap on the club's own page (`control/club_join.py`,
  `macro/club_join.html`), at the end of the tour or on the profile, which is
  also where a member leaves. The Chess page then asks for the chess.com
  username, and Marathon and Cycling for the Garmin profile. The club's
  captain gets a phone notification two minutes later, if the member is still
  in (`push.queue_joined`). Nobody puts themselves in Tennis.
- `User.founder` is set only by the admin, on the member's edit page. Never
  put emails in code.
- Google is the only sign-in (`auth/google.py`; `auth/gae.py` stands in until
  its keys are set in Admin > Sign-in). A Google account joins the member with
  the same email. Members who only used Facebook or GitHub, before
  those went, show under "No Google sign-in" in Admin > Members.
- The email is locked once a member has signed in with Google
  (`User.email_locked`): not even the admin changes it. The admin types it
  only for someone who hasn't signed in yet, so their Google account finds
  them. There's no "confirm your email". `User.verified` stays as a quiet
  guard: it's false only for an address a member once typed themselves, which
  gets no Founder tag and no one else's sign-in, until their next
  Google sign-in replaces it (`User.take_google_email`).
- Members never get an email, about anything (Lipis, 2026-12-23: "people don't
  read emails anymore"). The club tells them things by phone notification
  (`club_notify.py`, `slam_notify.py`, `push.py`), and whoever has none on
  finds it on the site. The only emails are the feedback form and the test
  email, both to the admin address (`admin_mail.py`).
- Each club can have one owner (`User.owns`), its captain, who runs its
  members on `/clubs/<key>/manage/`. Every founder does the same for every
  club but Tennis (`clubs.runs`); Tennis is the ranking and stays with its
  captain and the admins. What each club calls its captain is in
  `captains.py` (poker has a chairman); admin pages say Owner.
- Where the site opens (`User.tennis_first`, `control/club_home.py`):
  visitors and tennis players get the ranking, and so does anyone who ever
  was one (a set played, or an Elo that has moved from the starting one),
  whatever they do later on. A Prospect gets it until they pick another
  club. For everybody else `/` is about their clubs: with one club, that
  club's page with the homepage's cards around it; with more of them, or
  none with a page, a list of their clubs with what is on in each. Their
  menu is that club (or Home), History, Clubs, and Tennis, which opens the
  ranking at `/clubs/tennis/`.
  - Every tennis page stays open to everyone, only the menu, the landing and
    the footer (no Challenges, Slam or Race links in it) differ. The one exception is the challenges (Lipis, 2026-12-23): they are
    for tennis people, so a member whose clubs are not tennis gets no link to
    them and no mention (`challenges.can_see`, `show_challenges()` in the
    templates). The tour still shows them, as part of what Tennis is.
  - A link that means the ranking takes `ranking_url()`, not
    `url_for('welcome')`.
  - A club that gets a page of its own needs its icon in `club_home.ICONS`.
- A club can have a second name (`clubs.SECOND_NAMES`): the Agents are also
  the Dead Pixel Society. It shows on the club's own page and share image
  only; every list keeps the first.
- The mentor of the Poures (`mentors.py`) is one member, for life, set in
  code by username and never stored: `User.mentor` reads it. They wear a
  Mentor tag on their profile and their player page, a tennis player's too,
  the Agents page names them as its mentor, and in that club their group in
  the list says `mentor`. While no account has the username, the Agents page
  shows it linked to their GitHub profile.
- Meetings (`meetings.py`, `model.Meeting`, `control/meeting.py`): a club in
  `meetings.SLOTS` (the Agents) keeps them on its page, for its members
  only; visitors and other members get no hint of them. The club meets in
  one slot a week, set in code: the Agents on Wednesdays at 22:00, Greek
  time, online in a Meet. A slot holds no meeting by itself: any member asks
  for the next one, with one tap (a ping) or with a topic and a shaman, the
  member who leads it, and from then on it is on. There is only ever that
  one coming meeting, the next slot, on or none; the slot's day names it
  (`agents-2026-12-23`), so two members asking at once get the same one. A
  slot nobody asked for is gone the moment it begins.
  - The coming meeting: any member changes its topic, its link and its
    shaman, takes the empty shaman's seat with one tap or leaves their own,
    and says "I'm in" or takes it back. Whoever asked for it, whoever runs
    the club and the admins call it off. One that is over stays, with who
    was in; only whoever runs the club and the admins change it.
  - The link of the call is kept as an `https://` address only, and only the
    club's members ever get it: an admin from outside the club sees the
    meetings without it. The coming meeting shows it as its Join button, an
    older one doesn't, and the next meeting starts with the link that was
    saved last.
  - In Greek the pages say "Meeting", not «συνάντηση» (Lipis: "Ζήτα
    Meeting").
  - Phone notifications (`push.py`): the other members hear when somebody
    asks for a meeting, and all of them half an hour before it begins
    (`/admin/cron/meetings/` in `cron.yaml`, quiet when no meeting is on).
    Move the cron line together with `meetings.SLOTS`. A phone that can't
    take the reminder (off, no signal, saving battery) gets it up to half an
    hour after the start (`push.LATE`) and never later.
- Birthdays (`birthdays.py`): signed-in members see who has one coming up on
  the homepage and everyone's, month by month, on `/birthdays/` (also in the
  account menu), day and month only. Nobody else sees the year or the age: they
  are on the member's own profile and `/panta-rhei/`, and on the admin's edit
  page. Visitors see nothing.
- Removing a player only takes them off the ranking. Their matches, Elo,
  achievements and records stay, and their page says "Retired".
- Usernames can't be a site route's first segment, `old`, `p` or digits only.
- Phone notifications (`push.py`): players turn them on per device on
  `/profile/` (`site/push.ts`, `POST /app/push/`, `model.PushSubscription`);
  `sw.js` shows them. The VAPID key pair is made on first use and kept in the
  Config, so there's nothing to set up. The push service keeps one for a
  phone it can't reach for a day (`push.TTL`); news that is over sooner takes
  its own `ttl` (`push.ttl_until`).
  iPhones get them only from the Home Screen app (iOS 16.4+).
- An admin can send a message to the phones of the members they tick
  (`/admin/notify/`). It goes out in the request and is saved nowhere, so there
  is no history of it (Lipis, 2026-12-24).
- An edited or deleted match tells nobody (Lipis, 2026-12-23).
- The admins hear by notification only when someone joins, every time a member
  signs in, and about next week's birthdays (`push.queue_admins`). It goes to
  the devices where they turned notifications on: the Admin home says so when
  the one in their hand is off. Without a device on, both are on the
  Admin home.

## The tour of the clubs

`/tour/` is a set of full-screen story slides: a few for every open club, as
if the reader were its member. Founders get their own version, with where it
started and what a founder has.

- `tour.py` has the slides (order and words, no App Engine imports; tests in
  `tests/tour_test.py`), `templates/tour.html` draws each one's picture,
  `script/site/tour.ts` does the tapping. A club with a page of its own needs
  its stop in `tour.STOPS`, opening with a `cover`.
- It ends with all the clubs: a member taps one to join it, and again to take
  it back (`/profile/auto/`, as on the profile).
- Someone's first sign-in opens the tour (`auth.signin_user_db`); closing it
  goes on to where they were headed, a new member's own page.
- A slide moves on by itself after 5 to 9 seconds, by how many words it has;
  its bar and the Next button fill up until then. Holding the slide, the pause
  button or the space bar stop it. The last slide stays, and with reduced
  motion the tour starts paused.
- Names and numbers in the examples are made up and marked "Example". The
  players' photos and their credits are in `static/img/tour/players/`.
- The slide a reader left on is kept in their browser. Starting the tour, or
  saying no on the homepage card (`User.tour_seen`, `User.tour_hidden`), takes
  the card away. Until the end of 2026 (`tour.MARK_UNTIL`) Admin > Members has
  a compass next to whoever started it. The
  Clubs page and the account menu always have the link.
- The covers in `static/img/tour/` are the share images' scenes with no words:
  run `bin/tour_scenes.py` after changing one in `og_scenes.py`.

## The hidden tributes

`/rafa/`, `/roger/`, `/nole/` (and `/novak/`, which goes there) and `/fedal/`,
and for chess `/magnus/` (`/carlsen/`) and `/kasparov/` (`/garry/`),
tell the careers of the legends in plain data (`legends.py`,
`templates/legend.html`, `style/legends.css`).

- They are hidden: no page links to them, they're not in the sitemap and they
  ask search engines to stay out. Tests guard that. The ways in are the tour,
  where the players' photos quietly open their pages (`RIVAL_PAGES` in
  `control/tour.py`), and the two chess pages, which link to each other.
- A tennis player's page is his own story: his rivals are never named and nothing is
  a comparison or a "most ever". Fedal is the one page about two of them.
- The chess pages have famous games to replay: `Game` in `legends.py` holds the
  moves as in a PGN and what to say about some of them, `legends.replay` makes
  the positions with python-chess and `site/replay.ts` plays them. A board
  opens at `shown`, a big moment with moves still to come, and Play goes on
  from there. The evaluation bar comes from `chess/legend_evals.json`: run
  `bin/legend_evals.py` (needs Stockfish) with its key after changing a game.
- The two chess pages may talk about each other: `CROSSOVER` is what they did
  together, the same on both, with their 2004 game seen from his side. Carlsen's
  also has his jokes and his manners (`trolling`).
- `/crossover/` (`templates/crossover.html`) is the two of them together: the
  same story with both games of 2004 and their numbers face to face. Nothing
  links to it, not even their own pages. `og/legends/garry.jpg`, his half of its
  share image, is his side of `kasparov-1.jpg`.
- The admins have all of these at `/admin/hidden/`, behind one quiet link at the
  end of the admin home. A new hidden page goes in `hidden_pages()` in
  `control/admin.py`. The 418 and the page of the easter eggs are there too,
  with the potato in place of a share image.
- Carlsen's page ends with a small medal for everything he won (`golds`), kept
  quiet on purpose and with no animation. It takes a look too after he wins
  something.
- Carlsen still plays too (`legends.MAGNUS_UNTIL`): look at his titles after
  the World Rapid and Blitz, every end of December.
- Djokovic still plays, so his numbers are up to `legends.NOLE_UNTIL`: update
  both together.
- `/big3/` (`big3.py`, `templates/big3.html`, `site/big3.ts`,
  `style/big3.css`) is the three against each other: every match in the order
  it was played, the all vs all table that counts them by surface and stage,
  a fast replay that lights up on the table who won and the numbers each match
  changed, a "who won it?" game, the Grand Slams of their years, and Murray at
  the end. The table, the timeline and most of the numbers are counted from the
  matches and from `legends.py`. After an answer the game's button fills up and
  the end of that animation brings the next match, so its length in `big3.css`
  is the only place with the time. The page is as hidden as the rest. Its photo
  is Getty's embed (`big3.PHOTO`), never a copy of the file: it isn't a free
  photo.
- A photo needs its credit in `legends.py` (the page shows it) and in
  `static/img/legends/README.md`. The first one is the hero's; a copy in
  `og/legends/<key>.jpg` goes on the share image.

## The easter eggs

Nothing on the site mentions them, so no What's new card and no hint in the
copy.

- `site/eggs.ts` has the potato (seven quick taps on the logo open a box that
  asks for a password) and `WORDS`, what each password does. On a keyboard the
  words work typed anywhere outside a field, also with the keyboard left in
  Greek. A new hidden page needs its word there and in `eggs.EGGS`.
- `eggs.py` decides who takes a bagel on the match page (three sets to nothing
  or more, as the site keeps no games, or a comment that says 6-0) and when the
  white rabbit is out on the Agents page: Wednesdays from 22:00, the hours of
  their meeting. The shaman's words go only to that club's members.
- The 418 page (`/coffee/` and `/teapot/`, `control/error.py`) is an error page
  like the rest, there for anyone who types the address: the potato as a teapot
  (`bit/teapot.html`). Its egg is the tea: three taps on the teapot fill the
  glass. The words `418`, `coffee` and `καφές` lead there.
- For now they are for the admins only: `eggs.ADMINS_ONLY`. The server puts
  `data-eggs` on the header when they are on for whoever is looking
  (`eggs.is_on`), and the script, the bagel and the rabbit go by it. Set it to
  `False` to open them to everyone, visitors too. The photos in the tour are
  not behind it.
- What a signed-in member finds is kept on `User.eggs` with the day, and only
  the admins see it: the 🥚 count in Admin > Members and the list on the
  member's edit page. Visitors are not kept.
- Whoever finds them all (`User.eggs_all`) gets a potato that says so, a badge
  that only they see on their own pages, and through it the page `/potato/`
  (`control/egg.py`, `templates/potato.html`): the eggs and who else found them
  all. For everybody else that page is a 404 and nothing links to it. An admin
  opens it too, by its address, with what they haven't found kept secret.

## A member's own year

`/2026/mine/` is a member's own year in review: the slides of the tour with
their real tennis numbers, and a tall picture to share at the end. The club's
year stays at `/2026/`, open to everyone.

`/2026/<username>/` is the same for any member, worded as they see it. It is
hidden: nothing links to it and search engines are told to leave it out, but
whoever has the address opens it, signed in or not, on the same days as the
member (admins before Christmas too). Looking at someone else's doesn't count
as them having seen it.

- `my_year.py` has the dates, the order and the words (no App Engine imports;
  tests in `tests/my_year_test.py`), `review.py` the numbers,
  `templates/my_year.html` the pictures and `year_story.py` the picture to
  share, on the court of a match's story. A slide with nothing to say (no
  streak, no win, no award) is left out; who didn't play that year has none.
- It opens on Christmas Day (`my_year.READY`; admins can look before that) and
  the numbers follow every match until December 31. At noon that day everyone
  who played and has notifications on hears once (`push.year_ready`,
  `User.year_told`; `/admin/cron/year/` runs every day and does nothing on the
  others). No email.
- Until January 6 (`my_year.LAST_DAY`) the homepage has a card for it, gone
  once they look (`User.year_seen`) or say no (`User.year_hidden`). From
  December 1 to then (`my_year.TREES`) Admin > Members has a tree next to
  everyone with a year, which opens it: 🎄 once they looked, 🌲 before. Looking means getting past the
  first slide: pages are fetched ahead, so opening one proves nothing.
- After that it stays in the archive, `/years/`, with their other years.

## Panta Rhei

`/panta-rhei/` («Τα πάντα ρει», in the account menu): a member's life running
in seven units at once, after Lipis's
[Time Flies](https://github.com/lipis/time-flies), and what each of their clubs
makes of it. Lipis's rules (2026-12-23): only birthdays here, any other timer
stays on Time Flies; no round numbers for everyone, each club waits for its own;
signed-in members only and no Prospects (`panta_rhei.can_see`); notifications go
to the member alone.

- `main/panta_rhei.py` is the clock and who sees it, `main/worlds.py` the
  worlds; neither needs App Engine. The page is `control/world.py`, and
  `site/panta-rhei.ts` keeps the clock going and changes worlds. It counts from
  `User.birthday`, at noon Greek time, since there is no hour on the profile.
- A world (`worlds.WORLDS`, one for each club) is what the club sees in today
  and a table of marks, the numbers it cares about: a poker player's days are a
  hand with a card for every digit, an Agent waits for powers of two, Cycling and
  Marathon count a kilometre for every hour, Tennis, Chess and Warcraft III a
  point for every week. The marks are the same for everyone, only their days
  differ. A page opens on the club whose number comes next.
- A new club needs a line in `WORLDS`, a look in `panta-rhei.css` (the variables
  of `[data-world]`) and its words in `i18n.py`; `tests/worlds_test.py` fails
  without them. The words never say "you", "he" or "she": a member reads their
  own worlds and the others'.
- A page shows its own member's life. The others see it at
  `/panta-rhei/<username>/` once its member opens it (`User.world_open`, off at
  first), because it gives the birth year away. The admins open everyone's, with
  a lock on the closed ones; for anybody else a closed one is a 404
  (`panta_rhei.can_visit`).
- Of the poker players who opened theirs, the best hand of the day wears a crown
  (`worlds.best_hands`).
- `/admin/cron/panta-rhei/` (`cron.yaml`, every morning) is `push.numbers()`: a
  number is told on its day, once, to the member whose life comes to it.

## The summits

`/summits/` tells the trips of the crew. They are always called summits, in
both languages. Each has one name, in English, that is never translated, and
lists show the latest first.

- `summits.py` (no App Engine imports, tests in `tests/summits_test.py`) says
  when one was and works the map out: how `static/img/summits/europe.svg` is
  cropped to the pins and which side of its pin each name goes to. A summit
  that is off the drawing gets an arrow with its name. The drawing comes from
  `bin/summits_map.mjs`; both hold the same edges.
- `model.Summit` holds one. None is in the code. The tests make up their own (`tests/summit_samples.py`).
- They are personal (Lipis, 2026-12-23): whoever has been to at least one sees
  them all, and so do the founders and the admins (`can_read` in
  `control/summit.py`). For any other member every address under `/summits/`
  is a 404, the same as one that never was, and whoever is signed out goes to
  sign in. History's part and the What's new card show to the same people, and
  the sitemap and the share images leave the summits out. Anything new that
  names a summit has to ask `can_read` first.
- Summits are added, changed and deleted only in Admin > Summits, by the
  admins, who also say there who was where. The page lists the members who are
  in none, so nobody is left out by mistake. On a summit's own page whoever was
  there adds and removes its photos, and the admins pick the cover.
- A photo is made smaller on the phone (`site/summits.ts`) and again on the
  server (`photo.full_and_thumb`), which also leaves out what the camera wrote
  in it, the place included. `SummitPhoto` lists the photos and `SummitImage`
  holds the JPEGs, so a list never loads them.

## Slams

A Slam is the club's real tournament: sign-ups, a live draw, matches
played over weeks with no deadlines, and settling up at the end. One Slam
at a time; the same-day "tournament" card on the homepage is a different,
older thing.

- `slams.py` holds the rules with no App Engine imports (tested in
  `tests/slams_test.py`): default places, seeding and the draw, the rounds
  built from results, what changed (for notifications), who pays whom.
- Three formats: a knockout, a double elimination (a second bracket for
  whoever lost once, then one final) and groups followed by a knockout.
  `Slam.format` is the choice (`auto`: the site picks by how many are in);
  it is settled when the draw starts and kept in `draw['format']`. Each
  format is a plan (`slams.plan_of`): places that say where their two
  players come from (a line of the draw, the winner or the loser of an
  earlier place, a position in a group's table). `slams.play` fills a plan
  in, so pages, links and notifications never ask which format it is; a
  new format is a new plan.
- `slam_store.py` is the datastore side (`model.Slam`), `slam_notify.py` the
  notifications, and
  `control/slam.py` the pages: `/slams/`, `/slam/<id>/`, `/slam/new/`.
  Admins and the Tennis captain (the club's owner) run Slams and can do
  anything a player could do for themselves.
- Matches are never touched. The Slam keeps `links` (place in the bracket ->
  match ids) and works the bracket, the champion and the payments out again
  on every change (`slam_store.update`). The match hooks call
  `slam_store.match_saved` / `match_deleted` through `slam_store.safely`, so
  a Slam problem never breaks logging a match; opening the Slam page catches
  up with anything that changed behind its back (`catch_up`).
- A result is given on the Slam page itself (`/slam/<id>/log/`, a real match
  like the match form makes). A Result button, on the two players' own card
  and on every open match for whoever runs the Slam, opens a box that asks
  who won (`result_box` in `slam/slam_view.html`): a tap on a score is the
  answer, today's date and the usual surface go along unless they are
  changed, and the page comes back with that match where it was on the
  screen. A demo gives its pretend results the same way.
- As few taps as it takes, phones first: what the site can work out is filled
  in (the new Slam's name by season, `seasons.slam_name`, time, format and the money of the last one; the
  alternate for a place that opened) and folded behind "Change"
  (`.slam-fold`). Players are put in from a list of names that stays open
  (`pick_box`, `data-again`), and picking a reason is the confirmation of a
  withdrawal (`reasons_box`).
- The poster of the draw (`/slam/<id>/poster.png`, `slam_poster.py`) is a
  picture to pass around: 1080x1350, drawn on request with Pillow like the
  share images. It shows the draw as it came out on draw night and nothing
  that happened since (the stored draw is never rewritten): a bracket in two
  halves that meet at the trophy, the groups over their final rounds, or the
  main bracket of a double elimination over its final. `control/slam.py`
  (`poster_parts`) hands it the names in the reader's language; the address
  carries the language and a version (`poster_version`) that changes with a
  name or a photo, so copies can be kept. The Slam page opens it in a box
  with Share (the picture itself where the phone can share files, else the
  Slam's address) and Download: a picture box (`.picture-box` in `ask.css`,
  `common/share.ts`), the same one as a match's story.
- The stages of a Slam and its types keep their English names in both
  languages, wherever they are named (pages, the poster, phone
  notifications): Final, Semi-finals, Quarter-finals, Round of 16, Group,
  Knockout stage, Main bracket, Second chance; Knockout, Double elimination,
  Groups then knockout. The names live in `slams.py` (`ROUND_NAMES`,
  `FORMAT_NAMES`, `round_label`); a Greek sentence that names one uses the
  same word ("στα Semi-finals", "το Final").
- Two groups carry the names of two greats, as the ATP Finals name theirs
  (`slams.GROUP_NAMES`: Sampras Group and Agassi Group); one group is just
  "Group".
- The draw is made in one go when it starts and revealed step by step
  (`draw_revealed`); names that aren't revealed yet never reach the browser.
  The page asks `/slam/<id>/state/` every couple of seconds, and deferred
  tasks (`slam_store.tick`) move the draw along when nobody presses.
- The whole draw has ten minutes from its time (`slams.DRAW_WINDOW`).
  Whoever holds the button has all of them: the site steps in only at the
  last call (`slams.last_call`), when what is left is just enough to draw
  the names that are left by itself, and the room counts down to that
  moment. Nobody draws the last name: the button locks and it comes by
  itself (`slams.is_finale`, `slams.FINALE`). Every step the site takes is
  stamped with the time it was due, so a late beat never moves the end.
- Wildcards and alternates. The draw is kept as it was drawn (the replay
  of the draw night shows it); what happens to the field afterwards is a
  list, `Slam.changes`, and `slams.field(draw, changes)` gives the draw as
  it stands now. Everything that works the bracket out reads `Slam.field`,
  and `Slam.entrants` (who holds a place, and so who pays) comes from it.
  - A wildcard is a place given by whoever runs the Slam
    (`slam_store.wildcard`). Before the draw the player is simply signed up
    with it. After it they take a free place (`slams.late_place`): an empty
    line of a bracket, the bye of the lowest seed first, or the last place
    of the smallest group. A late wildcard is one more entrant, so one more
    fee in the pot.
  - Alternates are a list of players with no place (`Slam.alternates`).
    One of them can take a player's place over at any point
    (`slam_store.take_over`): what the player played counts for the place
    (`play(..., stands)` reads their matches as the alternate's, and a
    finished match still shows who really played it, `was_a`/`was_b`), a
    walkover they gave is a match again, and the alternate is the entrant
    from then on: they pay the fee, the player owes nothing, the pot is the
    same. With no alternate a drop-out stays a walkover.
  - One rule guards every such change, and taking the last one back:
    nothing that was played may be lost (`slams.keeps_play` compares the
    bracket before and after). So a wildcard can't take a bye whose holder
    played on, and an alternate can't undo a walkover whose winner did.
- Whoever runs the Slam can start the draw before its time
  (`slam_store.start_now`): the draw time becomes that moment, so the rest
  goes as on any draw night. The sign-up page asks for news now and then
  from the moment it's opened, which is how it notices.
- A Slam can open with no date for its draw (`Slam.draw_at` is None; never
  the Finals). Sign-ups stay open and there is no clock until somebody who
  is in, or whoever runs it, sets the date on its page
  (`slam_store.set_date`), which tells every player. Once set, only whoever
  runs the Slam changes it.
- The replay plays the draw again and carries on through the Slam:
  `/slam/<id>/story/` gives the boxes and group tables as they stood after
  the draw and after every match and drop-out (`slams.timeline`), and the
  page swaps them in one frame at a time.
- A demo Slam (admins only, one at a time) lives at a secret address, tells
  nobody, and keeps pretend results inside itself (`Slam.results`): it reads
  the real players and ranking and writes nothing else.
- A deleted member leaves the sign-ups before the draw; after it they count
  as withdrawn and show as "Former member" (`former.py`).

## The Race

The Race to the Poures Finals is the standings of a calendar year, at
`/race/` (this year) and `/race/<year>/`. The header and the phone tab bar
link to it whenever no Slam is on (`bit/header.html`).

- `slam_race.py` has the points with no App Engine imports (tested in
  `tests/slam_race_test.py`). Every match from January 1 to November 30
  counts, Slam or not: each set won is worth what it was worth in Elo
  (`rating.set_diff` on the ratings the match was rated with) and a lost set
  costs nothing. A Slam that ended in that time adds a bonus for its
  champion, its runner-up and whoever lost in its semi-finals
  (`slams.semi_final_losers`); a demo adds nothing. A player's total is
  rounded to whole points before the order is worked out, so two players
  who show the same points are level: more sets won goes first, then fewer
  matches. The constants on top of the file are the numbers to tune.
- `slam_store.race(year)` works the standings out from `match_cache.rows()`
  and the finished Slams, once per change to either. Nothing is stored and
  nobody's Elo changes.
- The places are for whoever can still play the Finals: this year, a player
  who left the ranking keeps the row and not the place
  (`slam_race.number`). A year that is over stays as it was played.
- `control/race.py` is the page.

## The Poures Finals

The Finals are a Slam with `Slam.finals_year` set (the year of the Race they
close) and `Slam.places` (4 or 8). Everything a Slam does, they do: the live
draw, the groups, drop-outs, settling up. What differs is who gets in.

- Whoever runs the Slams sets them up with the Slam form in Finals mode
  (`/slam/new/?finals=1`), from November 1 to January 31, once per Race, and
  beside a Slam that is still on. Nothing creates them by itself. The format
  is always the groups: two groups of four, semi-finals and a final with 8
  players, one group and a final of its top two with 4.
- The places go down the Race among whoever can still play
  (`slam_store.race_order`, `holders`). A holder confirms or says no, and a
  "no" passes the place to the next player, who is told
  (`slam_store.leave`, `invite_defaults`). Nobody else signs up, and only
  holders who confirmed are drawn (`entrant_dbs`).
- While the Race is still on, the places are "as it stands": they can be
  confirmed, nobody is called for one, and there is nothing to draw
  (`slam_store.draw_ready`). The draw can't be set before December 1.
- `slam_store.current()` gives the header to the Finals from the day their
  Race closes; a Slam that is still on keeps running beside them, and each
  page links to the other. A match counts for one of the two: the one whose
  page it was logged from, else the first drawn (`slam_store.match_saved`).
- The Finals add no bonus to any Race (`slam_store.race_results`).
- `/admin/cron/slam/` (`cron.yaml`, every morning) is `slam_store.daily()`:
  on `slam_race.nudge_days` (weekly from November 1) whoever has a match to
  play in a Slam hears that the Finals are coming; once the Race has closed
  the holders of an open Finals are called; and on `slam_race.setup_days`
  whoever runs the Slams is reminded to set the Finals up while nobody has.
- A demo of the Finals (admins) takes the Race as it stands and can be drawn
  at once.

## Poker

`/clubs/poker/` is still a coming soon page with a short sneak peek, open
to everyone and linked from the History card, the Poker club tag and What's
new. Who is in the club shows only to its members and admins
(`poker_club.can_see`); everyone else sees the seats face down. Poker
members also get a Nights section there, with "New night".

Poker nights are being built in steps. Step 1, cash games, is in:

- `poker.py`: the rules, with no App Engine imports. A night is two JSON
  lists, players and actions (buy-in, top up, out). The pot, who is still
  playing, who is up or down and whether the night can close are worked out
  from them. Money is in cents. A buy-in or top up can't go over the night's
  max, an out can't take more than the pot, and a night closes only when
  everyone is out and the pot is 0. A player takes back their own last tap
  within a minute; the host takes back any tap, unless that would break the
  money.
- The timer of a cash game (`poker.timer()`) runs by itself, from the first
  buy-in until the last player is out; the phones count between answers. How
  long a night was played is saved in `PokerNight.seconds` when it first
  closes, tournaments too (from the start of the clock to the last one out or
  the deal), and reopening the night doesn't change it.
  A tournament shows its total time (`poker_tour.timer()`) small and faint
  under the clock once the add-on break is over (a freezeout: its first break). `poker_stats.seconds()` reads it, or works it out for older nights; the
  Poker page shows each night's time and the total to everyone.
- `model.PokerNight` holds a night. `poker_store.py` finds nights, decides
  who sees and does what, changes a night in a transaction (each change
  bumps `step`). A new night notifies nobody: the host sends the invite
  (WhatsApp or the share sheet) from its page.
- `control/poker.py` serves `/poker/new/`, `/poker/<id>/` and its
  `edit`, `delete`, `qr.svg`, `live/` (the live part of the page, or 204
  when `?step=` hasn't changed) and `act/` (every tap). `site/poker.ts`
  polls `live/` and posts taps with fetch, so the page never reloads. When
  the night starts, closes or opens again the whole page is fetched once more
  in place (`refresh()` in `common/nav.ts`), because its top changes too.
- Who: any Poker member hosts; the host, whoever runs the club (its owner
  and the founders) and admins act as host, on every night and on the demo
  (`is_host()`): they tap for anyone, a member at the table only for
  themselves and the guests.
  Nights that are coming or on show only to Poker members and to
  whoever has the table's link (`?k=<token>`, also as a QR code), kept in
  the session. Guests have no account: the host or a member at the table
  adds them by name, or they add themselves from the link. The link opens
  that one night only. A closed night shows to everyone, with who played and
  the places; its money (buy-in and blinds too) and its address only to the
  Poker club and the admins, so a guest sees the money of their own night
  while it is on and not after. A Prospect sees the money of the closed
  nights they played or have the link of.
- The place of a night is `PokerNight.place`; the pages call it «Γιάφκα»
  (Yavka). Nobody's places are saved: a night is at its host's own, by the
  name the crew gives it (`poker_store.own_place()`, as in Geoσπιτο), at
  another member's, by theirs, or elsewhere, and then the host types where.
  The set-up form has to tap the host's own, those of the last nights, typed
  ones too, and one more tap away the other members' by name
  (`poker_store.places()`). With nothing said it is at the host's own too;
  only a special night waits for its host to say.
- The house rules (`/rules/poker/`) are only for the Poker club, with the
  founders and the admins (`rule_changes.can_join()`). Signed out goes to the
  sign-in page, any other member gets a 404. Every link to them, and the
  poker Elo rules on `/rules/`, asks `show_poker_rules()` first; they are not
  in the sitemap and have no share picture. The one exception is a night that
  hasn't closed: whoever sees its page, guests too, has the Rules button there,
  which opens them with `?night=<ref>` (`poker_store.reads_rules()`), with a
  way back to the game and without the ideas for changing them. A guest who
  sits down gets one line that points to them, and to a human for the rest.
- Changing the rules: under them a member puts an idea for one rule
  (`rule_changes.py`, `model.RuleChange`). They only edit it, one of the board
  (the founders) comments first, then every member gets one comment, and all
  of them vote yes or no on each. An open page asks for them
  again every few seconds (`site/rule-changes.ts`); nobody gets a
  notification or an email. Admins decide, which closes it, and two days later
  (`rule_changes.KEPT`) it is deleted with its votes and comments: by whoever
  opens a page that asks for the ideas, or by `/admin/cron/poker/` in the
  morning. A pull request that changes a rule in `rules_poker.html` adds one to
  `rule_changes.EDITION`, which deletes the decided ideas once it is live,
  without waiting for the two days.
- A demo night (whoever runs the club and the admins, `can_demo()`) lives at
  `/poker/demo-<token>/`, tells nobody and stays off every list but theirs.
  There is one in the whole app: a new one is saved over the old one
  (`replace_demo()`), so its address never changes. The phones still open on
  the old one see the new one at their next question, and on the same evening
  everyone is already at the table. `PokerNight.made` tells the two apart: the
  pages ask for themselves again, and a tap meant for the old one is dropped.
- Admin > Poker (`/admin/poker/`) is a table of every night in the datastore,
  hidden ones too, whatever the Poker page shows. A row opens its date and
  place, all that can change there; behind its dots are the night's own page
  and Delete, which takes any night, also one with money in it or a finished
  one (on the night's own page only one with no buy-ins goes). Nothing there
  touches the game: no taps, no results, no opening a closed night again.
- A deleted night can come back for 30 days (`poker_store.KEEP_DAYS`).
  `delete()` moves it, whole, into a kind of its own (`model.DeletedNight`),
  so no page, list or count of `PokerNight` can find it and none has to skip
  it; `restore()` puts it back as it was, at the same address. The message
  after a delete has an Undo, for whoever deleted it; the admins also have
  the list, with a Restore each, under the table in Admin > Poker. A demo or
  a New Year's night stays deleted while there is a newer one. The morning's
  job lets go of the old ones (`/admin/cron/poker/`). A demo that a new demo
  replaces is not kept.

Step 2, tournaments (freezeout and rebuy), is in too:

- `poker_tour.py`: the rules, no App Engine imports. Buy-ins and rebuys
  (single or double), one add-on each, and going out (`bust`); the places
  are the reverse order of going out, and the host can swap two. The
  payouts follow the plan's split by field size, rounded to 5 euros with
  first place taking the rest; the host can change them once late
  registration closes, or make a deal (the players left share what is due
  and tie in the Elo).
- The clock is one source of truth in `PokerNight.clock`; `normalize()`
  moves through the levels that ran out. Every four levels there is a
  10 minute break and then the next level starts by itself; a rebuy
  tournament also has one after its last rebuy level, for the add-on, and
  the next level closes rebuys, late registration and add-ons. Late
  registration is a rule of the club (`poker_tour.DEFAULTS`,
  `rules_poker.html`), not a choice on the set-up form: four levels in a
  rebuy, two in a freezeout. Anyone playing pauses the clock, sets the
  minutes left (a tap on the time opens the choices) or changes the level; `site/poker.ts` counts down between
  answers and warns in the last minute.
- Poker Elo (`poker_store.elo()`): every closed real tournament in order,
  one game against the whole table (K 32, start 1500); guests play as 1500
  and keep nothing; demos never count.

Step 3, the Poker page (`/clubs/poker/`):

- `poker_stats.py` (no App Engine imports) works out the money tables (net
  result, nights, tournament wins, paid places, best night; guests never
  count), the Elo ranking with tournaments played and the last change, and
  a summary of each past night.
- Everyone sees the Elo ranking and the past nights with who played and who
  won; the money tables (this year and all time) and the pots show only to
  Poker members who are no longer Prospects, and admins
  (`poker_store.sees_money_page`). The nights to come stay for members.
- Until the first real night closes the page stays the coming soon page.
  The sneak peek stays after it too, for visitors and whoever is not in the
  club; the club's members and admins lose it with the first night they know
  of, played or to come (demos and other people's invitations don't count).
  The poker Elo rules are on `/rules/#elo-poker`, for whoever sees the
  house rules.
- All December every poker page wears Christmas trees and lights:
  `seasons.py` says when and where, `bit/christmas.html` and
  `christmas.css` draw them. A look only.
- The tennis pages wear the tour's season (`seasons.tennis_season`): one
  strip under the top bar that fades into the court at its right end, with
  the season's name (in English in both languages) and its last day. Hard
  until the Australian Open final, clay until Roland Garros, grass until
  Wimbledon, hard again until the ATP Finals, then winter until the first
  Sunday of the new year; every season ends on a Sunday. `bit/season.html`
  and `seasons.css` draw it; `?season=clay` (or `hard`, `grass`, `off`)
  shows any look on any day. A look only: the ranking, the Elo and the Race
  never know about it.

Step 4, the extras:

- The big clock, `/poker/<ref>/clock/`: a dark full screen page for a
  screen at the table, asking `live/?view=clock` (`poker/clock_live.html`)
  like the night's page; it asks the browser to keep the screen on.
- `poker_tour.length()` estimates how long a tournament runs (the set-up
  form, counting on 8 players, and the page before the start);
  `poker_tour.chips_for()` turns a stack or a buy-in into chips of each
  value (the same split is in `site/poker.ts` for a typed amount).
- Η Πρωτοχρονιάτικη Πόκα (`PokerNight.special`): a cash game every
  1 January at 02:00. From 20 December the captain, the founders and the
  admins have a button for it on the Poker page (`poker_store.new_year_start()`), until one
  of them presses it and hosts it: one a season, its id is its year. It opens with no place: the page says by
  when it is confirmed, two days before, and that morning the host gets a
  notification if it still has none (`/admin/cron/poker/`,
  `push.poker_places()`). Its max buy-in is 50 €, and 100 € once it has been
  on for three hours (`PokerNight.later_max`, `poker.max_now()`).
  It is invitation only (`PokerNight.private`, `invited`): only the host,
  whoever runs the club and the invited know it exists. For everyone else it
  is a 404 (`poker_store.knows()`, asked in `control/poker.get_night()`), it
  has no link or QR code, and it stays out of the tables, the records and the
  admin's activity after it closes too. The invited get a notification
  (`push.poker_invite()`) and answer; whoever runs the night can answer for
  them.
- `poker_stats.records()`: the poker records on the Poker page (wins, best
  Elo ever, biggest field won, nights; the money ones for members only).
- An admin links a guest who made an account later (`/poker/<ref>/link/`,
  `poker.link_guest()`): the guest's place, actions and deal become the
  member's, so the tables and the Elo follow.

## Share images

Every page's picture for chat apps and social cards is drawn on request with
Pillow (`og_image.py`, served by `control/og.py`), 1200x630, in Greek, from
live data. The address carries a `v` that changes when the picture would, so
chat apps fetch the new one.

- The plain court is the look of the site: players, head-to-heads, matches,
  the year and the records. The home page is the top three of the ranking on
  the Tennis club's own scene.
- Members show with the picture the site has for them (`avatars.py`): the
  uploaded photo, else Google's, else Gravatar or its robot. The last two are
  fetched from there and kept in memcache for a day; if that fails, the image
  draws the member's initials.
- A club with a page has a scene of its own (`og_scenes.py`), drawn by code
  and not from a file: Tennis is a hard court with a racket and a ball on its
  way, Poker a felt table with a hand of Texas Hold'em,
  Warcraft III a night sky with the banners of the four races, the Marathon
  the bend of a track, Cycling a mountain stage, Chess a board with a few
  pieces, and Agents a screen with a potato in dark glasses and one dead
  pixel, in front of the Matrix code. A scene is drawn once per instance at
  twice the size, with its art on the right and the left kept for the words;
  `Look.room` says how far the row of numbers may run.
- What goes on a scene is live: the nights and players of Poker (nothing
  before the first night, like the page), how many play each Warcraft race,
  the club's best Garmin records, the chess podium.
- A member's picture (`og_player`): a tennis player gets the tennis card,
  with small icons of their other clubs next to the kicker. Anyone else gets
  the look of the first of their clubs in club order, faded behind the photo,
  with icons for the rest; a club without a scene stays on the court.
- The other pages of a club (the tennis rules, the Slams, the Race, a poker
  night) show its scene too: `PAGES` and `PAGE_CLUBS` in `control/og.py`, by the
  page's `html_class`. A chat app that opens the link of a poker night lands
  on the sign-in page, so that page shows the poker picture and nothing about
  the night. Raise `PAGES_VERSION` when these pictures change.
- The Clubs page is a piece of every scene (`og_scenes.TILES`), tennis the
  biggest.
- To give a club a scene: add a `Look` to `og_scenes.LOOKS` and its part to
  `og_scenes.TILES` under the club's key, a route in `control/og.py` and `og_image=` on its page.
- The install dialog's pictures (`/og/install/narrow.png` for phones,
  `wide.png` for computers, in `control/pwa.py`) show the whole club: the
  logo, the name and every club out of `clubs.CLUBS`, tennis first and big.

## The story picture of a match

- Every match has a tall picture for an Instagram story
  (`/match/<id>/story.png`, `match_story.py`): 1080x1920, drawn on request
  with Pillow like the share images. The court from above in the colour of
  its surface, the winner on the far side of the net, the score hung on the
  net with a ball between the numbers. Instagram covers the top and the
  bottom of a story with its own buttons, so nothing that matters is drawn
  there (`SAFE_TOP`, `SAFE_BOTTOM`).
- A match that counts for a Slam is a night session: the dark blue of the
  Slam page around a lit court, the Slam's name with the trophy over it, the
  round on the near baseline and the winner in the gold of the seeds. The
  winner of the final who took the trophy is the Champion.
- `control/match.py` (`story_parts`) hands it the words in the reader's
  language; the address carries the language and a version
  (`story_version`) that changes with a word or a photo.
- The match page has a Story button that opens the picture in a box with
  Share and Download. A website can't send a picture straight to Instagram's
  stories and can't put a link on one: only Instagram's own Link sticker
  does. So Share hands the picture to the phone's share menu and copies the
  match's address at the same tap (`data-copy` in `common/share.ts`), ready
  to paste in the sticker, and a line in the box says so.
- Story pictures stay tennis themed wherever it fits: court, net, ball and
  trophy. Players and Slams can get theirs the same way.

## The logo

- `static/img/logo.svg` is the logo: the potato on a lime rounded tile. It
  stands for all the clubs, so it carries nothing of any one of them. Pages
  link it through `logo_url()` (`control/logo.py`), which adds the deploy
  version so phones fetch a new one after a deploy.
- The pictures made from it, to render again whenever it changes (a headless
  browser screenshot of the SVG works): `logo-192.png` and `logo-512.png`
  (the tile with see-through corners, for the manifest and the feedback email),
  `icon-192.png`, `icon-512.png` and `apple-touch-icon.png` (a full lime
  square with the potato at 92%, so a phone's mask never cuts it),
  `favicon.ico` (16, 32 and 48 px, the potato a tenth bigger at 16 and 32)
  and `main/og/logo.png` (512 px, for the share images, the launch screens
  and the poster of a Slam).
- The founder mark (`founder-mark.svg`) and the `everything` club icon are
  the same potato with nothing on it but a spark. `tests/logo_test.py`
  checks the sizes, the edges and that the three share one outline.

## The old site

`/old/` serves the 2023 version of the site from `main/old/` with the
current data, read-only, using prebuilt CSS in `main/static/old/`. It has its
own styles, so it answers htmx requests with `HX-Redirect`: links to it from
the live site always do a full load.
