# Architecture

Where things live and how they fit together. If it's your first day, read
Layout and Elo, then come back for the rest when you need it.

The bigger features have their own pages: [tennis.md](tennis.md) (Slams, the
Race, the Finals, the year in review), [poker.md](poker.md) and
[extras.md](extras.md) (the tour, share images, the logo and other odds and
ends).

- [Layout](#layout)
- [Front end](#front-end)
- [Elo](#elo)
- [Reading matches](#reading-matches)
- [Users and players](#users-and-players)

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
      task.py             deferred tasks: day-by-day Elo, rank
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
  cuts a day in two (`match_batches()` in `control/welcome.py`). The lists
  with the older matches come ready made from memcache (`old_matches()`), until
  a match, a player or a Slam changes. Restart the dev server to see a change
  to `matches.html` in them.
- **Live pages** (the Slam draw room, poker nights) poll the server every
  few seconds and swap their own part.
- The service worker (`templates/sw.js`, served at `/sw.js`) caches
  `/p/...` files and shows an offline page.

## Elo

The heart of the whole thing, and the reason nobody can fudge their way up the
ladder.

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

The short version: never query all the matches yourself.

Use `match_cache` for anything that needs all matches
(`match_cache.matches()`, `match_cache.player_matches(key)`), and
`match_cache.cached(name, compute)` for data derived from them
(`cached_text()` for a long piece of HTML). The cache is invalidated by the
Match put/delete hooks. A plain full `Match` query on every request made
pages slow, and so did asking the datastore for the matches of two players or
the last match of one.

## Users and players

Who is who, who may do what, and who gets told about it.

- A player is a `User` in the Tennis club: that is the same as being on the
  ranking (`User.is_player`). Only its captain or an admin puts them there.
- `User.clubs` are the clubs a member is in (keys in `main/clubs.py`). They
  pick all of them themselves but Tennis.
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
- The site sends no email at all. The club tells members things by
  phone notification (`club_notify.py`, `slam_notify.py`, `push.py`), and
  whoever has none on finds it on the site.
- Each club can have one owner (`User.owns`), its captain, who runs its
  members on `/clubs/<key>/manage/`. Every founder does the same for every
  club but Tennis (`clubs.runs`); Tennis is the ranking and stays with its
  captain and the admins. Taking a member out has an Undo next to the
  message. What each club calls its captain is in `captains.py` (poker has a
  chairman); admin pages say Owner.
- A member's phone shows to the others as a WhatsApp button.
  `User.sees_phone_of` says who gets it: tennis players, founders and admins
  for everybody, a captain for the members of their own club, and those
  members for their captain. Not a Prospect, though: anyone can sign in and
  join a club. Never on a public page.
- The way to the captain is a button at the top of the club's own page
  (`macro/captain.html`), for its members only. A club with no page has it on
  its card on `/clubs/`.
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
    the footer (no Challenges, Slam or Race links in it) differ. The one
    exception is the challenges: they are for tennis people, so a member whose
    clubs are not tennis gets no link to them and no mention
    (`challenges.can_see`, `show_challenges()` in the templates). The tour
    still shows them, as part of what Tennis is.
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
  `meetings.SLOTS` (the Agents) keeps them on its page, for its members only;
  visitors and other members get no hint of them. The club meets in one slot a
  week, set in `meetings.SLOTS`. A slot holds no meeting by itself: any member
  asks for the next one, with one tap (a ping) or with a topic and a shaman,
  the member who leads it, and from then on it is on. There is only ever that
  one coming meeting, the next slot, on or none; the slot's day names it, so
  two members asking at once get the same one. A slot nobody asked for is gone
  the moment it begins.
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
  - In Greek the pages say "Meeting", not «συνάντηση».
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
- The Admin home (`/admin/`) is the control room of the whole club, not of
  tennis: who is in, what is coming up, the last 30 days and a row for every
  club (`control_room.py`). The Elo and ranking tools sit further down. A club
  that gets something new to plan or to finish adds it to `coming_up()` and
  `room()` in `control/admin.py`, and to `activity.py`.
- An admin can send a message to the phones of the members they tick
  (`/admin/notify/`), and a captain to everybody in their club, from its
  manage page. The captain's is signed with their title
  (`push.club_signature`); founders don't get the box. It goes out in the
  request (`push.send_all`) and is saved nowhere, so there is no history of it.
- An edited or deleted match tells nobody.
- The admins hear by notification only when someone joins, every time a member
  signs in, and about next week's birthdays (`push.queue_admins`). It goes to
  the devices where they turned notifications on: the Admin home says so when
  the one in their hand is off. Without a device on, both are on the
  Admin home.
