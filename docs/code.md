# The code

Python 3.14 and Flask on Google App Engine, with its datastore. The front end is
plain CSS and TypeScript built by Vite, and htmx swaps the pages in place.

## Run it

You need [uv](https://docs.astral.sh/uv/), Node.js 22 and pnpm. No Google
account: the cloud parts are faked on your computer.

    pnpm install
    pnpm dev              # http://127.0.0.1:8080/

Sign in with any made-up email and tick "administrator". It starts empty: add a
few members, put them in Tennis and log some matches. Your data is in
`temp/storage/`; delete it to start again.

    python3 run.py -t     # the tests
    uv run ruff check --fix . && uv run ruff format .
    pnpm fix && pnpm check && pnpm build

## Where things are

    main/            the app
      *.py           the rules of each feature, most with no App Engine in them
      model/         what is saved
      control/       the pages, one file per area
      templates/     HTML (Jinja)
      static/src/    CSS (style/) and TypeScript (script/)
      drawings/      the Excalidraw files of the guide
      config.py      the club's name and numbers
      i18n.py        the English for every Greek text
      i18n_es.py     the Spanish, i18n_da.py the Danish and i18n_ru.py the Russian
      cron.yaml      the jobs of every hour, day and week
      old/           the 2023 site, read-only
    tests/           one file per feature
    bin/             scripts you run by hand

Every feature starts with a comment on top of its file that says how it works and why.
Read that first: `guide.py`, `branches.py`, `training.py`, `support.py`, `thoughts.py`, `rating.py`,
`live_score.py`, `off_tour.py`, `fans.py`, `match_story.py`, `press.py`, `slams.py`, `slam_race.py`, `bets.py`,
`slips.py`, `chips.py`, `poker.py`, `poker_tour.py`, `poker_persona.py`, `poker_career.py`,
`big_table.py`, `announcer.py`, `clubs.py`, `invites.py`, `tennis_profile.py`, `chess_profile.py`, `chess_tour.py`,
`chess_title.py`, `camps.py`, `teams.py`, `diplomas.py`, `academy.py`, `animals.py`, `flow.py`,
`bulldogs.py`, `packs.py`, `meetups.py`, `studio.py`, `instagram.py`, `push.py`, `branch_tree.py`,
`statutes.py`, `sofa.py` and `shares.py`.

The lobby is one room for everybody (`control/lobby.py`, `lobby/room.html`), and the guests of a
special night get the same one with other things on its table (`control/lounge.py`). What is
outside its window comes from `seasons.shelter()`. A phone shows only the middle of it, so
whatever matters stands there.

From the big button of a poker night to its first cards there are ten minutes, on every screen:
`count()` in `poker_notify.py` starts them, `poker/night_count.html` and `site/poker.ts` are the
page of the night, `poker/room.html` a screen in the room, and `COUNT` in `poker_tv.py` the TV.
The TV has them at two tables: `sides()` in there says who is a hero and who is a villain, and
`stacks()` how many chips are drawn. The costumes that all of poker wears are in
`poker_heroes.py`, and `macro/persona.html` draws them.
What the phones at the table say while they play is in `poker_table_notify.py`.

The small TV in the header is `control/tv_header.py`: what is on it, for whom, and where a tap
leads. `poker_board.py` is what it says of a night of poker, and `site/tune-in.ts` asks again
while a page stays open.

Poures TV is many small files. `tv_guide.py` has the channels and what is on at every hour,
`control/tv_shows.py` the shows, `control/tv_kids.py` the ones for the kids, `replays.py` and
`control/tv_replay.py` the matches that are played again, and `control/tv_spots.py` the ads.
`control/tv_new_year.py` is the change of the year in every club, and which second belongs to
whom is in `site/clubs-midnight.ts`. The one of Poures MTV is `site/mtv-drop.ts`.
`crazy.py` is what it takes to be one of the crazy ones, and they (`control/tv_crazy.py`) and
the public figures (`control/tv_figures.py`) are a show and an ad each. So are the works of
art of `paintings.py` (`control/tv_gallery.py`), and at the end of every second break the
browser puts one more of them on by itself (`site/tv-programme.ts`). The other breaks end with a
random segment: `segments.py` has the jokes, the riddles and the sums, `control/tv_segments.py`
draws them from all that we have played, and `control/tv_slams.py` the ones about the next Slams.
Which one is on is up to a hat in the browser (`site/tv-hat.ts`), and what moves in them by itself
is in `site/tv-segments.ts`. What the shop has is in
`control/tv_shop.py`, the blackboard of the pub in `control/tv_board.py` and the real ads in
`control/tv_friends.py`. The ad of the summer camp, in Spanish for everybody, is in
`control/tv_malaga.py`. The Grand Slams out there are in `real_life.py`, and `control/tv_real.py`
puts the one that is on between the ads. Whose turn it is of the ads (`site/tv-turns.ts`), how
often one of them is real (`site/tv-real.ts`) and when the TV changes channel by itself
(`site/tv-zapping.ts`) is up to the browser, because only the browser knows what has really been
on. What No. 1 wears, drives and gives away is in `control/tv_number_one.py`, and `pourcedes.py`
is the car. The ads for a night of the poker club that is ahead are in `control/tv_reunion.py`
and `control/tv_new_york.py`, and what the characters say in them in `poker_promo.py`. Its last
hours, in numbers, are in `control/tv_build_up.py`, and their place in the day is `BUILD_UP` in
`tv_guide.py`. Who was there, on the day after, is in `control/tv_day_after.py`, and
`poker_store.hears_after()` says who may hear it. What there is to drink, at the bar and on the table, is in `control/tv_bar.py`,
and the places of the club, open and abandoned, are in `control/tv_houses.py`.
The paper of old Manhattan, for the last evening of 2026, is in `old_city.py`, with its subtitles,
and `control/tv_old_city.py` puts it on; `PAPER` in `tv_guide.py` is where it goes.
Photos of an evening, each in the place of an ad, are in `control/tv_photos.py`, and the file with
them comes in by the door of `control/page_files.py`. On the last evening of a year a clock in the
corner of the whole screen counts down (`waitForYear` in `site/tv-programme.ts`), and at midnight
the TV goes live to the place of a big night (`macro/live_from.html`), with the big fireworks of
`site/poker-tv-sparks.ts` over it.
What the big nights are called is in `poker_store.SPECIALS`, and their logo, PSOP, in
`macro/psop.html`.
`control/tv_programme.py` puts all of it on a page, `tv_desk.py` is what somebody has changed
by hand, and `control/tv_owner.py` the control room that they do it from. `site/tv-window.ts`
takes the picture out of the browser, and `control/big_screen.py` puts it on a huge screen, with
a phone for its remote. In the room of a poker night that screen has the big table instead: what
is on it is in `big_table.py`, `control/table_screen.py` says which night and for whom, and
`poker/big_tv.html` is the button on the page of the night. A TV stays on for hours, so `site/tv-dress.ts` puts the
styles of a new version on it while it plays. Its script is the old one until somebody loads
the page again. `tv_follows.py` is who follows what, and `control/tv_bells.py` is what their
phones say. `audience.py` counts who is watching now, and `tv_ratings.py` keeps how many they
were on each day. The music is in `gigs.py`, `tracks.py` and `flyers.py`, `band_story.py` draws
it for Instagram, and `mp3.py` reads an MP3 without a library.

Poures MTV is one show with one scene (`control/tv_mtv.py`), and `mtv.py` is what there is to say
about a song. The rest is up to the browser: whose turn it is (`site/mtv-order.ts`), the player and
all that goes around it (`site/mtv.ts`), and the five notes (`site/mtv-sound.ts`). It goes by the
clock of the site and not by the one of the device, which can be wrong (`common/clock.ts`). The
drawings are in `macro/mtv.html`. A new material for the sign is a name in `SKINS`, its colours in
`mtv.css` and a way to play the notes. A TV that is on may have an older script, so a page says that
it has the player when it asks for the programme (`?music`), and hears nothing of the channel
otherwise.

What a band, a record and a song of it are, and when one may be on, is in `mtv_bands.py`.
`control/mtv_acts.py` is what each band has on the channel right now, and every MP3 goes through
it. An MP3 has no picture, so `site/mtv-clip.ts` draws one to its loudness. Bands come in at the
studio (`control/mtv_studio.py` and `site/mtv-studio.ts`), whose small screen is the channel itself
without a player (`site/mtv-monitor.ts`). `mtv_desk.py` has the premiere, and `control/mtv_spots.py`
the ads for both on the other channels. A new set for a band to pick is a name in `LOOKS`, a drawing
in `macro/mtv.html` and its styles in `mtv.css` and `mtv-spots.css`.

A band with its pass has the same page of the studio (`control/mtv_pass.py`). The pass stands behind
the ref of the band in every address on it, and `way(ref)` puts it there. A view that the band may
use as well has `@band_too` instead of `@runner_only`, and asks `is_band()` for what is only for
whoever runs the channel. How the pass looks is in `macro/mtv_pass.html`, and once more in
`band_pass_card()` of `og_cards.py`, for the chat.

The Studio is a club on top of the same bands: `studio.py` has its rules and `control/studio.py` its
pages. A band is one `model.MtvBand` for both, with the same records, songs and pass. `signed` says
that it is in the Studio, and `deal` is its yes to that, which sets `yes`, the one of the channel,
as well. Every address of a whole song asks `studio.is_out()`. Its desk has the same shelf as the
studio of Poures MTV (`macro/mtv_studio.html`) and the same buttons, so they are only in
`control/mtv_studio.py`, where `mtv_acts.produces()` lets in whoever runs the Studio.

Who comes to its concerts is in `control/band_tour.py`, and the T-shirt of whoever was there in
`tour_shirt.py`.

Poures Radio is `station.py`: the songs, and what is said between them. What is on at any moment is
in `site/station-clock.ts`, where the songs of the Studio's bands are guests: the server says which
ones an hour has and after how many of ours (`studio.on_radio()`), and it says the same for as long
as the hour lasts, so nobody hears a song change in the middle. `site/station.ts` is the page and
the player that goes on on every other page, and `site/station-voice.ts` whoever talks. What it
reads out as news are lines of the spots of the TV (`KINDS` in `control/station.py`). The songs are
written note by note in `site/station-songs.ts`, but no phone plays the notes: `bin/radio_songs.mjs`
makes files of them.

The score of a Slam match that is played again, over the page that somebody is on, is in
`control/score_replay.py`, and `site/score-replay.ts` plays it.

The virtual match on the court of triangles is no live match, and nothing in the datastore.
`virtual_match.py` plays it, shot by shot, and says where the ball and the two are at every second,
`control/tv_virtual.py` adds the scoreboard, and `site/virtual-match.ts` plays that by the clock, with
the court in `site/virtual-court.ts` and the players in `site/virtual-player.ts`. A change to what
happens on the court needs new `MATCHES`, and a test says so.

The contract at the end of a training is in `hiring.py`, with the jobs that are open. What a chat
and whoever isn't signed in see of any contract, this one or another, is in `contracts.py`.

The pass of `/box/` is drawn for Instagram in `box_story.py`.

How the app gets on an iPhone is in `iphone.py`.

The mountains of Snow are in `mountains.py`, with what somebody has read of each and where. Their
page is `control/mountain.py`, their weather `mountain_weather.py`, which asks Open-Meteo once an
hour at most, and `site/mountain.ts` draws the map, with the file that `bin/mountain.py` makes of it.

Who the Academy is, its own team and its press room are in `control/academy_house.py`. The contract
of somebody on that team has no member on it and `Contract.for_academy`, and `teams.house()` is who
they are now.

The welcome of the Academy, that plays by itself, is in `control/academy_welcome.py`: a scene is a
line in `SCENES` and a picture in `academy/welcome.html`, and `site/academy-welcome.ts` is the clock.

What whoever runs the Academy has in their room is in `branch_desk.py`, `newcomers.py`,
`academy_calls.py`, `outings.py` and `blackboard.py`. The clubs that it is friends with, and who
links us with them, are in `academy_friends.py`, and what we say about Málaga is in `malaga.py`.
Metrisis, the friend that measures athletes, has a page of its own (`metrisis.py`), and the numbers
on it are worked out in the browser (`site/vo2.ts`).
The page that an athlete gets there for something good that they did is in `athlete_pages.py`,
and what it can be for in `deeds.py`.

Its sauna, and who may know when it is hot, is in `sauna.py`.

The guide, one page with a drawing for everything, is in `guide.py` and `control/guide.py`. Its
drawings are files of Excalidraw in `drawings/`, and `bin/guide_drawings.mjs` makes the pictures
out of them. `site/guide.ts` draws them again, stroke by stroke.

## The data model

[Open the drawing in Excalidraw](https://excalidraw.com/#url=https://raw.githubusercontent.com/lipis/poures-club/main/docs/data-model.excalidraw):
the main models of `main/model/`, their fields and how they connect. Shift+1 shows
all of it.

The source is [data-model.excalidraw](data-model.excalidraw). When a change makes
the drawing wrong, open it from the link, fix it and save it over that file.

## Send a change

Not a member of the crew? Fork it and send a pull request from there. For anything
big, open an issue first.

1. Branch from the latest `main` and name it after the change, like
   `poker-break-color`.
2. Keep it small. Add tests for anything with logic in it.
3. Open a pull request that says what changes in plain words, with a picture if
   you can see it. Use made-up players.
4. If it makes a page in `docs/` wrong, fix the page too.
5. The `test` check must pass. An admin merges it, and that puts it live.

**AI agents, also:** open it as a draft, never push to `main`, and merge only
when the owner says so. Stick to [decisions.md](decisions.md), and don't add
anything that needs a manual step in the Google Cloud console.

## House style

- **Phones first**, about 375px wide, then big screens up to 2560px. Nothing runs
  off the screen.
- **Two page widths**: `.container` for almost everything, `.container-fluid` for
  the few pages that need the whole screen. Fill the width with columns
  (`layout.css`), don't narrow it.
- **Colours** only from `open-color.css` (`var(--oc-*)`), mostly teal and blue.
- **Icons** only from Bootstrap Icons, flags from `flag-icons`. **No circles**:
  rounded rectangles.
- **Text** is Inter, headings and big numbers Manrope, handwriting Mansalva, and what
  belongs to No. 1 is in GFS Didot, like the statutes and the founders' shares. The words on
  the drawings of the guide are in Excalifont (`typography.css`).
- **Words**: Greek inside `_()`, with its English in `i18n.py`, Spanish in
  `i18n_es.py`, Danish in `i18n_da.py` and Russian in `i18n_ru.py` in the same
  change. The long texts of the rules and privacy pages are in their templates,
  once per language. Russian has three plurals (1 день, 2 дня, 5 дней), so a word
  next to a number is told the number: `_('μέρες', n=days)`. `i18n.py` says how
  they are written, and `counted()` gives them to a script.
  Greek says παίχτης, club, No. 1, η παρέα, Πουρές and Πουρέδων. Admin pages are
  in English. Never mention languages on the site.
- **Admin tables**: the whole row opens, and Delete hides behind the dots.

## Easy to get wrong

- **A GET never changes anything.** Pages are fetched ahead, as soon as a link is
  touched. Saving is always a POST.
- **Never query all the matches.** Use `match_cache`.
- **No page waits for chess.com**, which takes a second or two to answer. It shows what we
  know and asks once it is there: `chess_profile.stage()` and `site/chess-now.ts`.
- **Today is the day in Greece**: `slam_store.today()`, never `date.today()`. The server's
  clock is on UTC, where it's still yesterday for two or three hours after midnight. The
  day of a saved time is `slam_store.local_date()`.
- **A filter that speaks the language of whoever looks** goes into the templates through
  `i18n.as_filter()`, as `num` does. Any other one that gets only a constant (`{{21.4|num}}`)
  is worked out once, for everybody.
- **Elo is worked out, not edited.** `task.py` rebuilds it day by day from the
  earliest match that changed. After changing `K_FACTOR` or `START_ELO`, run the
  recalibration from Admin.
- **Scripts live across pages.** Start things in `initPage()`, use `every()`,
  `later()` and `pageSignal()` so they stop, and open pages with `visit()`.
  Sign-in, downloads and live tables need `hx-boost="false"`. What has to go on while
  the page changes is next to the `<body>`, not in it, and never moves from there: an
  `<iframe>` that is moved starts again.
- **A TV can be on all day, with the script of this morning.** From page to page only the
  `<body>` changes. A page that can't do without the new one has `bit/new_script.html`, which
  loads all of it again, once. A question to the server says what its script can do, and an
  answer that it wouldn't understand sends it to such a page (`stage_for()` in
  `control/poker.py`, `news()` in `control/poker_tv.py`).
- **One thing with music at a time.** Whatever starts to play says `musicStarts()`
  (`common/music.ts`), and what was on before it stops.
- **What floats at the bottom of a phone stands on `--tabbar-height`**, never on a number:
  there may be more than the tabs there. A page without tabs says `--tabs-height: 0px`
  (`header.css`).
- **Ask before you show.** Use the check that exists: `sees_phone_of` for phones,
  `poker_store.is_member` for everything of the poker club, which is a closed one
  (`clubs.CLOSED`: where others see the clubs of a member, `User.public_club_keys`, and
  where they see who plays, `poker_persona.masked()`), and `poker_address.on_night()` for
  where one of its places is, which is for even fewer. A visitor doesn't even hear of a
  closed one: `poker_store.known_clubs()` for a list of the clubs, `unheard_clubs()` in a
  template. Then `auth.crew_required` for a page of the crew,
  `show_slips()` for the money on a match (the free chips are for everybody), `show_poker_rules()` for the poker rules,
  `has_stories()` for a button to Instagram and `instagram_tags()` for whom to tag in a picture,
  `can_see`, `can_read` or `knows` for private pages. Whoever signed in may still be
  new: `User.in_lobby`, and they see what a visitor does. The others are `User.in_crew`.
  Then make sure the sitemap and the share pictures don't give it away.
- **What one member says to another isn't news of the club.** Its notification says who it is
  from, `push.send(..., by=...)`, because two people may not want to hear from each other for a
  while.
- **A new page gets a share picture of its own**, or a chat shows that of the whole site for it. The
  short way is a drawing with the words of the page next to it: an SVG in `og/pages/`, a line in
  `og_cards.SCENES`, and a route with `scene()` of `control/og.py` next to the page.
- **A share picture has the same door as its page**, and with it goes
  `jpg(..., private=True)`, so that nothing on the way keeps it. They are drawn in
  `og_image.py`, `og_cards.py` and `og_live.py`, 1200x630 and under 600 KB, or
  WhatsApp shows nothing.
- **A chat keeps the first picture of a link that it gets.** So nothing goes on it that
  changes by the minute, such as a live score. That is for a story: `live_story.py`.
- **The link of a contract gives nothing away.** All of them show the same closed folder. Whatever
  else gets signed here has its address in `contracts.PAGE` and its preview from
  `contracts.graph()`, and asks whoever isn't signed in with `auth.ask_who()`, which does it at
  that same address. On `/signin/` a chat would read nothing but the sign-in page.
- **A name goes into a headline as it is**, with no article and for whoever it is. A new
  one is a line in `headlines.py`, with its translations like any other text.
- **A page that covers the header**, as the slides of the tour do, includes
  `bit/tune_in_slot.html` itself: a live match shows on every page.
- **The header has to fit on a phone**, and a live match takes half of it. Anything small and
  new up there goes into `.topbar-signs` (`bit/header.html`), and what matters more before the
  rest: the last ones go when there is no room, and nothing ever pushes the page sideways.
- **The decorations of Christmas have one switch**, `seasons.christmas()`, which is
  `christmas_now()` in a template. Whatever has a tree, a string of lights or a Santa hat on it
  asks there, and never goes by a date of its own. Snow is only the winter: `snow_now()`.
- **There is one countdown at a time.** A new one for the header is a line in
  `control/countdown.py`, which picks. One on a page has `data-countdown`, and `header.css` does
  the rest: the header keeps quiet there.
- **Taps can arrive twice.** Every poker button carries `poker.mark()`, and one at the
  dinner of a bet says how many there should be, not one more; keep it.
- **So can the taps of a live match, and from two phones.** Each says which score it saw
  (`seen`) and has a mark of its own (`live_store.tap()`), and one that says again what
  somebody else has just said waits for a second tap (`live_score.already()`). Nothing
  about the score is saved but the taps: `live_score.replay()` works out the rest. What
  happens to the match besides them goes in its log (`live_store.happened()`).
- **A live match may count for nothing.** A virtual one and one off the tour never become a saved
  match, and `LiveMatch.counts` says so. One off the tour may have a guest in it, whose key has
  nobody behind it (`former.guest_key()`): get the two with `former.members()`, or with
  `former.there()` where a deleted member has to be None, and never with `key.get()`. A guest has
  no username either, and so no page: in an address they are `slips.name_of()`.
- **A deleted live match waits on the side**, with the match that is saved of it
  (`live_store.delete()`), so that `live_store.restore()` can put everything back. Whatever a
  live match starts to leave somewhere else has to go and to come back with it.
- **A show of Poures TV is made once, for everybody**, as for somebody without an account, and
  kept for some minutes. So it never asks who is signed in: what it may know is in its
  `viewer`. What can't wait goes into `tv_programme.pulse()`. A function that looks something
  up for it has `@once` (`once.py`), or the datastore hears the same question from every show,
  and whoever turns the TV on waits. A new one is a function with `@show` in
  `control/tv_shows.py`, a template for each kind of picture in `tv/show/`, and its name in a
  zone of `tv_guide.py`.
- **A bell of Poures TV rings with news**, never because it is that time again. A new one is
  `bell` on a zone of `tv_guide.py`, and a function in `control/tv_bells.py` that says all that
  its show has. Each piece of news has a mark, the same for as long as it is the same news:
  without one that is its text in Greek, so nothing in there may count the days.
- **Nothing in the browser is called an ad**, or a blocker hides it. On Poures TV they are
  spots, in the addresses and the classes too. A new one is a function in
  `control/tv_spots.py`, a template in `tv/spot/` and its look in `tv-spots.css`, and it
  asks the same check as the page that it opens. A new thing in the shop is one in
  `control/tv_shop.py`, with its name in `THINGS`, its picture in `tv/goods.html` and its stage
  in `tv-shop.css`. An ad that is filmed has the same picture a few times, each with more lights
  on (`tv/film.html`), or one picture for every shot (`tv/shoe.html`), and it doesn't start
  before all of them are there. An ad has to look
  right in every shape that the TV has: wide, small, almost square on a phone, and very wide on
  a phone on its side.
- **A random segment is a function with `@segment`**, in `control/tv_segments.py`, with a
  template in `tv/spot/` and its look in `tv-segments.css`. It gets the dice and gives what its
  template asks for, with `draw`, which is what the browser knows it by, so that nobody sees the
  same one twice. The shows of them have the dice of the day, and everybody has to get the same:
  nothing in there may use `random` by itself, or a link that isn't the same for all. It is
  drawn from what the programme has looked up already, and a test says when one asks for more.
  A joke is a line in `segments.py`, in all five languages.
- **Poures Radio plays files, in one `<audio>` and nothing else.** An iPhone with its screen off
  stops the Web Audio of a page, and with it any file that goes through that on its way out. So a
  song that has changed needs `bin/radio_songs.mjs` again, which also gives it another address, and
  a test says so when a file and `station_files.json` are not of the same day. A new one is a take
  in `site/station-songs.ts` and a name in `SONGS` of `station.py`, in all five languages, and
  everything that it says has to sound right when a machine reads it: no dashes and no brackets.
- **The real news are written by hand**, in `real_life.py`: a Grand Slam or who has just won it,
  one line of ours, and the page where somebody has read it, in all five languages. Each comes on
  and goes off the air by itself, on its first and its last day. The mark on them
  (`tv/spot/real.html`, `tv-real.css`) and its blue are for them alone.
- **Whatever is on the screen of Poures TV is also in a window of 432 by 270**, that somebody
  sees from the corner of an eye. It is the same template, so look at it there too:
  `/tv/window/`. A match in it is `live/part.html` with `alone`, and what is under the
  screen of a match goes in `live/under.html`, which isn't in there.
- **The court of a live match has a look**, once it is of a Slam: that of the real one, from
  `seasons.LOOKS`. Everything that shows a match says its `data-surface` and its `data-look`,
  and has the colours of `courts.css`. The pictures have the same ones in `og_courts.py`, and
  a test says when the two aren't the same any more. What only the court of a Slam has is
  drawn in `live/looks.html`.
- **`:is(b, span)` weighs as much as a class** once it is built, because of the copy for older
  browsers. A rule for `span` alone that comes after it loses.
- **The rules of a member's own place** for a poker night are in `house_rules.py`. A new one
  needs its drawing in `img/house/`, its sound in `site/house-sound.ts`, and its spot in the
  house: `macro/poker_home.html`. The ones that matter most come first, as the first five of a
  place are on its cards. An animal is never on one: it sits on the table itself, so its key
  goes in `table()` of `macro/poker_house.html` and in `PETS` of `site/house.ts` too. The form
  sends all of itself with every tap, so whatever else changes a place goes through
  `poker_house.save()`: a form that was opened before that is old, and loads again. The gang of
  a place is saved by its name, so a changed one in `poker_turf.py` is lost to whoever had it.
  The links to order a deck, chips or a mat go to the page with the endpoint `poures_chips`,
  and without one they aren't there.
- **Where a place really is** isn't part of it: it has a model and a form of its own, and only
  `poker_address.py` says who reads it. A page that shows a place gets the address from
  `poker_address.on_night()` and draws it with `macro/place_letter.html`, never from anywhere
  else. A link with an address in it is `data-uncounted`, because Google Analytics notes where
  a link leads. In a test it is always a made-up one.
- **The bottles that people bring to a poker night, their shop and its hours** are all in
  `bags.py`. A day on which the shops close early goes in its `LAST_HOURS`, and without one
  the page has only the hours of any week. The kinds that somebody can bring from anywhere else
  are in `OTHERS`. What goes in a glass on the table and in which colour is in there too, in
  `DRINKS` and `COLOURS`, and every kind has its own glass in `macro/poker_glasses.html`.
- **The screens in the room of a poker night** are two pages on their own: the big table of any
  night (`templates/poker/big_table.html`), and the clock of a special one until the cards are
  dealt (`templates/poker/room.html`). They are written the way it was in 2015, because old
  tablets and old TVs have to run them. No arrow functions, no `let`, no `gap` in there, and a
  test looks. They take nothing from the rest of the site, so a change to the styles doesn't
  reach them either.
- **The page of a huge screen** (`templates/tv/big.html`) is written the same way, because a TV
  has the browser of the year that it was made in. It only holds a frame and never loads again:
  then the screen wouldn't be full any more, and nobody is there to press the button. What is in
  the frame has `is-big` on it, and `big-screen.css` takes away all that somebody could press.
  The page of a poker night fills the screen with that same page, in a frame on top of itself
  (`site/poker-full.ts`).
- **Club keys and usernames are addresses.** Never rename a key in `clubs.py`.
- **A member has one username, in two fields.** `User.nickname` is how they wrote it, and
  what everybody sees. `User.username` is the address that comes out of it. Only
  `User.rename()` changes them, both at once. A member that the code calls by name, such as
  the mentor, comes from `User.known()`, because they can pick another username too.
- **The name of whoever signs up is put in Greek once**, when the account is made
  (`greek_spelling.py`). One that comes out wrong is a line in `greek_names.py`. The search of
  the lists reads names in another way, in the browser: `site/greeklish.ts`.
- **A fan isn't a member, and may have no account.** Whether somebody is one goes through
  `fans.find()` and `fans.sections_of()`, never `User.fan`: that is only their number, which stays
  after they leave, and also when they join the club that they were a fan of. `Fan.idol` and
  `Fan.bands` stay too, so ask `fans.idol_of()` and `fans.bands_of()`. A new section is a line in `fans.SECTIONS`, its colours in `fans.css`,
  its gate in `fans.html`, and the last thing that happened there in `LATEST` of `control/fan.py`,
  for the set in the header. What rings for it in the morning is in `FOR_FANS` of
  `control/tv_bells.py`.
- **Whoever comes from outside for a team has an account too** (`User.outsider`), but is no
  member. Whatever goes through everybody asks `User.members()`, never all the users, and
  `auth.login_required` doesn't let them in. What is theirs as well asks for
  `auth.account_required`. A member in a team is a member like any other: only the
  contract knows (`Contract.worker_key`).
- **`/box/` is the homepage of whoever comes from outside** (`control/box.py`), and where
  people ask for the diploma. Until they have it (`User.is_walk_on`) they are for the members
  alone: whatever shows somebody from outside asks `hears_of()` in `control/team.py`.
- **In a box and with a diploma are two questions** (`diplomas.py`). Whoever was in one before
  there were diplomas stays there without: `diplomas.lacks()` says whether somebody can be
  hired, and never whether they stay. A contract that both have said yes to can still wait for
  it (`Contract.agreed`). Then it has no days, and its seat is taken.
- **A contract may have no member on it**, when it is only for the list that everybody
  hires from. Whatever is about somebody's team asks `teams.everyone()`, never all the
  contracts. It may also be no contract yet, when somebody has only asked for the seat
  (`Contract.applied`): that is for the two of them alone, in `teams.applicants()` and
  `teams.applications()`.
- **When something works another way, so does its drawing in the guide.** To change one, open
  its two files in `main/drawings/` at https://excalidraw.com, `.wide` for computers and `.tall`
  for phones, save them over the old ones and run `bin/guide_drawings.mjs`. A text in there is a
  key of `i18n.py`, in Greek. `tests/guide_test.py` knows the numbers that are in them, and says
  when a text doesn't fit in its box in one of the languages.
- **A drawing that only the crew may see** isn't in `OPEN` of `control/guide.py`, and a chapter
  is in `CREW` of `guide.py`. The others get another drawing or no chapter at all, and no gap.
- **The records of the clubs with a watch** are worked out in `garmin_club.py`, and those of
  the mountains, which no watch keeps, in `trails.py`. The last twelve months, with no
  records in them, are in `flow.py`.
- **The flag next to a name** is `teams.flag_of()`, whoever it is, and on the pages of chess
  `chess_profile.flag_of()`. `User.country` of a member is where they live, and nobody else
  sees it.
- **Nobody gets into a club by themselves, and nobody is put in one.** Both go through
  `invites.py`: whoever wants in says yes, and so does whoever `keeps()` the club. Where an
  admin puts right by hand who is in which club, `invites.forget()` goes with it.
- **Whatever somebody runs without being an admin is a branch**: a class with its rules, the
  `small` print of its contract and the `steps` of its training in `branches.py` or next to its
  pages, `{{branch.card(key)}}` in the room that it is run from and `{{branch.door(key)}}` on
  its page. The admins give it in Admin > Departments, so it needs no field and no page for that.
  On the tree there (`branch_tree.py`) it has a line about `why` it exists, and it hangs from
  the one that it is a part of (`under`). A step that they do for real right there has a
  template of its `own`, and no "I did it". With `known` everybody may hear of it: it is on the
  tree of the crew too (`control/organization.py`, where `PAGES` says which page its seat leads
  to), it can be an open position, and whoever signs for it has a business card
  (`og_cards.business_card()`).
  When the code lets them do more or less than before, their rules change with it, and they are
  asked to sign again. When the way a seat is given changes, or who decides something, its
  article in `statutes.py` changes too.
- **Who may do something there?** `branches.runs()`, never the field that says whose it is:
  it is theirs before they have signed for it, and they can't do anything with it yet. For the
  clubs that is `clubs.runs()`, for the poker nights `poker_store.runs_club()`. A page that
  says to the others whose it is asks `branches.runner()`, or `User.open_clubs`.
- **What somebody told the support is for two**: them and whoever answers. The two ways in are
  `theirs_or_stop()` and `ours_or_404()` in `control/support.py`. Whoever has no account has
  nothing but the address, with its token, so it goes on no list. What is about a closed club
  is only for its members, on both sides (`support.answers()`). A page that is open isn't read
  yet, as it may have been fetched ahead: the script says when it is.
- **A new club** needs its line in `clubs.py`, what the support says when somebody presses it
  (`support.SAYS`), what it is for in `branches.WHY` and its place on the tree in
  `branch_tree.LIMBS`, its sign for the back of the cards in `card_shapes.py`, and for the badge
  of a founder its line in `founders.py` and an outfit in `macro/potato.html`; one with a page
  also needs its icon in `club_home.py`, a stop in `tour.py`, a world in `worlds.py` and a
  scene in `og_scenes.py`. The tests tell you what is missing.
- **A form that adds somebody new takes them from Google Contacts too**: a `Picker` next
  to its page says what goes in which field (`control/contact_pick.py`), and `pick()` of
  `macro/google_contacts.html` is the button next to the name.
- **Private pages**: read the comment on top of the file before you touch one. Never
  write in the repository whose it is or where it is. What such a page says comes in a file,
  from the form at the bottom of the page or with `bin/page_file.py`. The script only leaves
  it at the door of the site, with a signature, and it goes on the page when whoever may add
  it says so in the admin (`control/page_files.py`). The pages of the athletes make themselves,
  and need no file.
- **Python packages**: `uv add`, then the `uv export` line in `pyproject.toml`.
