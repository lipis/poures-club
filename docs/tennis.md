# Tennis

Centre court. This page is about everything around the ranking: the Slams, the
race to the end of the year and the pictures to brag with. How the Elo itself
works is in [architecture.md](architecture.md#elo).

Don't read it top to bottom. Pick the part you're about to touch.

- [Slams](#slams)
- [The Race](#the-race)
- [The Poures Finals](#the-poures-finals)
- [A member's own year](#a-members-own-year)
- [The story picture of a match](#the-story-picture-of-a-match)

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
  in (the new Slam's name by season, `seasons.slam_name`, time, format and the
  money of the last one; the alternate for a place that opened) and folded
  behind "Change" (`.slam-fold`). Players are put in from a list of names that
  stays open (`pick_box`, `data-again`), and picking a reason is the
  confirmation of a withdrawal (`reasons_box`).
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

## A member's own year

`/2026/mine/` is a member's own year in review: the slides of the tour with
their real tennis numbers, and a tall picture to share at the end. The club's
year stays at `/2026/`, open to everyone.

There is a version of it for the others to read too, worded as they see it.
Nothing links to it and search engines are told to leave it out. Looking at
someone else's doesn't count as them having seen it.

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
  everyone with a year, which opens it: 🎄 once they looked, 🌲 before. Looking
  means getting past the first slide: pages are fetched ahead, so opening one
  proves nothing.
- After that it stays in the archive, `/years/`, with their other years.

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
