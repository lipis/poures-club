# The extras

Everything that isn't the ranking, a match or a poker night: the tour, the
hidden corners, the trips and the pictures in your chat. The undercard, but a
good one.

As with the rest, jump to the part you need.

- [The tour of the clubs](#the-tour-of-the-clubs)
- [The hidden tributes](#the-hidden-tributes)
- [The easter eggs](#the-easter-eggs)
- [Panta Rhei](#panta-rhei)
- [The summits](#the-summits)
- [Share images](#share-images)
- [The logo](#the-logo)
- [The old site](#the-old-site)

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
  Marathon and Cycling slides show the reader's own records and places instead,
  with no mark, when their Garmin has any (`own_records` in
  `control/tour.py`). The
  players' photos and their credits are in `static/img/tour/players/`.
- The slide a reader left on is kept in their browser. Starting the tour, or
  saying no on the homepage card (`User.tour_seen`, `User.tour_hidden`), takes
  the card away. Until the end of 2026 (`tour.MARK_UNTIL`) Admin > Members has
  a compass next to whoever started it. The
  Clubs page and the account menu always have the link.
- The covers in `static/img/tour/` are the share images' scenes with no words:
  run `bin/tour_scenes.py` after changing one in `og_scenes.py`.

## The hidden tributes

A few pages tell the careers of the legends we grew up watching. They are
hidden on purpose: nothing links to them out in the open, they're not in the
sitemap and they ask search engines to stay out. Tests guard that. Admins have
the full list behind a quiet link at the end of the admin home.

- The stories are plain data in `legends.py`, drawn by `templates/legend.html`
  and `style/legends.css`. The one with every match between three of them is
  `big3.py`, `templates/big3.html`, `site/big3.ts` and `style/big3.css`.
- A new hidden page goes in `hidden_pages()` in `control/admin.py`.
- A tennis player's page is his own story: his rivals are never named and
  nothing is a comparison or a "most ever". The pages about more than one
  player are the exception, and so are the chess ones.
- The chess pages have famous games to replay. `Game` in `legends.py` holds the
  moves as in a PGN and what to say about some of them, `legends.replay` makes
  the positions with python-chess and `site/replay.ts` plays them. A board
  opens at `shown`, a big moment with moves still to come. The evaluation bar
  comes from `chess/legend_evals.json`: after changing a game, run
  `bin/legend_evals.py` with its key (needs Stockfish).
- Some of them still play, so their numbers go stale. `legends.NOLE_UNTIL` and
  `legends.MAGNUS_UNTIL` say up to when they're right: update the date and the
  numbers together. Carlsen's need a look after the World Rapid and Blitz,
  every end of December, and his medals (`golds`) whenever he wins something.
- In the three-way page the table, the timeline and most of the numbers are
  counted from the matches. After an answer the game's button fills up and the
  end of that animation brings the next match, so its length in `big3.css` is
  the only place with the time. Its photo is Getty's embed (`big3.PHOTO`),
  never a copy of the file: it isn't a free photo.
- Every other photo needs its credit in `legends.py` (the page shows it) and in
  `static/img/legends/README.md`. The first one is the hero's; a copy in
  `og/legends/<key>.jpg` goes on the share image.

## The easter eggs

There are some, and no, this page won't tell you where. The site never mentions
them either, so no What's new card and no hint in the copy. If you came here to
cheat, go and hit some serves instead.

If you work on them:

- `eggs.py` has the list and who gets what, `site/eggs.ts` the front end,
  `control/egg.py` and `control/error.py` the pages. A test checks that the
  two lists match, so a new one goes in both.
- They are for everyone, visitors too. `eggs.ADMINS_ONLY = True` hides them
  again from all but the admins: the server puts `data-eggs` on the header when
  they are on for whoever is looking (`eggs.is_on`) and almost everything else
  goes by it.
- What a signed-in member finds is kept on `User.eggs` with the day. Only the
  admins see it, in Admin > Members. Visitors are not kept.
- At `eggs.OPENS_AT` finds a member gets a badge only they can see, and what
  it opens. What they haven't found stays a secret there too.
- `/admin/eggs/` has them all in sections, with who has found what. A new one
  needs its place in `eggs.GUIDE` too; a test checks it.

## Panta Rhei

`/panta-rhei/` («Τα πάντα ρει», in the account menu): a member's life running
in seven units at once, after [Time
Flies](https://github.com/lipis/time-flies), and what each of their clubs
makes of it. The ground rules: only birthdays here, any other timer stays on
Time Flies; no round numbers for everyone, each club waits for its own;
signed-in members only and no Prospects (`panta_rhei.can_see`); notifications
go to the member alone.

- `main/panta_rhei.py` is the clock and who sees it, `main/worlds.py` the
  worlds; neither needs App Engine. The page is `control/world.py`, and
  `site/panta-rhei.ts` keeps the clock going and changes worlds. It counts from
  `User.birthday`, at noon Greek time, since there is no hour on the profile.
- A world (`worlds.WORLDS`, one for each club) is what the club sees in today
  and a table of marks, the numbers it cares about: a poker player's days are
  a hand with a card for every digit, an Agent waits for powers of two,
  Cycling and Marathon count a kilometre for every hour, Tennis, Chess and
  Warcraft III a point for every week. The marks are the same for everyone,
  only their days differ. A page opens on the club whose number comes next.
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
- `model.Summit` holds one. None is in the code. The tests make up their own
  (`tests/summit_samples.py`).
- They are personal: whoever has been to at least one sees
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

## Share images

Nobody clicks a grey box in the group chat, so every link brings a picture.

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
  the bend of a track, Cycling a mountain stage, Chess the green board of
  chess.com at the end of a famous game, and Agents a screen with a potato in dark glasses and one dead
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
  `og_scenes.TILES` under the club's key, a route in `control/og.py` and
  `og_image=` on its page.
- The install dialog's pictures (`/og/install/narrow.png` for phones,
  `wide.png` for computers, in `control/pwa.py`) show the whole club: the
  logo, the name and every club out of `clubs.CLUBS`, tennis first and big.

## The logo

A potato. Long story.

- `static/img/logo.svg` is the logo: the potato on a lime rounded tile. It
  stands for all the clubs, so it carries nothing of any one of them. Pages
  link it through `logo_url()` (`control/logo.py`), which adds the deploy
  version so phones fetch a new one after a deploy.
- The pictures made from it, to render again whenever it changes (a headless
  browser screenshot of the SVG works): `logo-192.png` and `logo-512.png`
  (the tile with see-through corners, for the manifest),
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
