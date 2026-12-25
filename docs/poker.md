# Poker

Our home games, live on everybody's phone: buy-ins, the clock, who is out and
who won. It was built in steps, and this page follows them.

Two things to keep in mind before you deal yourself in:

- **The money has to add up.** The rules are plain Python with no App Engine
  imports (`poker.py`, `poker_tour.py`), so test every change there.
- **What happens at the table stays at the table.** Before you show anything
  new about a night, check who may see it (the "Who" part below).

## The page and the cash games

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
  the deal), and reopening the night doesn't change it. A tournament shows its
  total time (`poker_tour.timer()`) small and faint under the clock once the
  add-on break is over (a freezeout: its first break). `poker_stats.seconds()`
  reads it, or works it out for older nights; the Poker page shows each
  night's time and the total to everyone.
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
- Bad signal: a tap that doesn't get through is sent again by itself for a
  minute, and a line at the bottom (`poker/lost.html`) says so, or that what
  shows may be old. No money goes in twice: every button for a player carries
  the `poker.mark()` its screen showed, and the server drops a tap whose
  player has changed since (`poker.tapped()`), be it the same tap again or two
  phones at once.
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
  name the crew gives it (`poker_store.own_place()`), at
  another member's, by theirs, or elsewhere, and then the host types where.
  The set-up form has to tap the host's own, those of the last nights, typed
  ones too, and one more tap away the other members' by name
  (`poker_store.places()`). With nothing said it is at the host's own too;
  only a special night waits for its host to say.
- The house rules (`/rules/poker/`) are only for the Poker club, with the
  founders and the admins (`rule_changes.can_join()`). Signed out goes to the
  sign-in page, any other member gets a 404. Every link to them asks
  `show_poker_rules()` first; they are not in the sitemap and have no share
  picture. The one exception is a night that hasn't closed: whoever sees its page, guests too, has the Rules button there,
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
  everyone is already at the table. It starts with 4 members, its host too, and
  2 guests (`fill_demo()`): whoever played the last nights, then the rest of
  the club. `PokerNight.made` tells the two apart: the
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
  (single or double; two each at most until the clock starts, `room()`),
  one add-on each, and going out (`bust`); the places
  are the reverse order of going out, and the host can swap two. The
  payouts follow the plan's split by field size, rounded to 5 euros with
  first place taking the rest; the host can change them once late
  registration closes, or make a deal (the players left share what is due
  and tie in the Elo).
- The clock is one source of truth in `PokerNight.clock`; `normalize()`
  moves through the levels that ran out. There are 16 (`poker_tour.LEVELS`),
  the same for every new night, and the last one goes on until the end.
  The night's page lists them only until the clock starts.
  Every four levels there is a 10 minute break and then the next level
  starts by itself; a rebuy tournament also has one after its last rebuy
  level, for the add-on, and the next level closes rebuys, late registration
  and add-ons. Late registration is a rule of the club
  (`poker_tour.DEFAULTS`, `rules_poker.html`), not a choice on the set-up
  form: four levels in a rebuy, two in a freezeout. Anyone playing pauses
  the clock, sets the minutes left (a tap on the time opens the choices) or
  changes the level; `site/poker.ts` counts down between answers and warns
  in the last minute.
- Poker Elo (`poker_store.elo()`): every closed real tournament in order,
  one game against the whole table (K 32, start 1500); guests play as 1500
  and keep nothing; demos never count.

Step 3, the Poker page (`/clubs/poker/`):

- `poker_stats.py` (no App Engine imports) works out the money tables (net
  result, nights, tournament wins, paid places, bubbles, best night; guests
  never count), the Elo ranking with tournaments played and the last change, and
  a summary of each past night.
- The bubble is for who finishes one place outside the money. The pages only
  ever say "Bubble", so it fits everyone and nobody has to say their gender
  (`poker_stats.bubble_out()`). Nothing is saved: it comes from the taps, the
  payouts and the deal, so older nights count and a fixed mistake fixes it too.
  It shows in a finished night's results, in the money tables and as a badge
  on the member's page, only to whoever sees the poker money. There is none
  when the winner takes it all. While the table is on the bubble, the faces
  still in fade in and out at random inside a small one in the corner of the
  felt (`poker/bubble_faces.html`), on the big clock too.
- When a tournament ends, the green box lists who got paid, in gold, for
  whoever sees the poker money; everyone else gets the trophy alone. Under them
  is what the game was like (`poker_stats.story()`): how long it ran, the last
  level, the heads-up, the first one out. What tells how much went in (blinds,
  rebuys, add-ons, chips) is again only for whoever sees the money.
- Everyone sees the Elo ranking and the past nights with who played and who
  won; the money tables (this year and all time) and the pots show only to
  Poker members who are no longer Prospects, and admins
  (`poker_store.sees_money_page`). The nights to come stay for members.
- Until the first real night closes the page stays the coming soon page.
  The sneak peek stays after it too, for visitors and whoever is not in the
  club; the club's members and admins lose it with the first night they know
  of, played or to come (demos and other people's invitations don't count).
  The poker Elo rules are on `/rules/#elo-poker`, for everybody; the link
  from there to all the house rules is only for whoever sees those.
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
  value, shown on the felt.
- The special night (`PokerNight.special`) is a cash game once a season. When
  it opens and starts is in `poker_store.new_year_start()`: from then on
  whoever runs the club has a button for it on the Poker page, and the first
  one to press it hosts it. It counts as the year that is ending, in its name
  and its address (`PokerNight.year`; its id is the year after), one a year,
  and can still be opened until the end of 7 January, for that same evening.
  Its page calls it the last poker of that year and its date says the year it
  is played in; never write "this" or "last" year about it. It opens with no
  place, and the host gets a reminder if there still is none when it should be
  confirmed (`/admin/cron/poker/`, `push.poker_places()`). Its max buy-in can
  go up later in the night (`PokerNight.later_max`, `poker.max_now()`). It is
  invitation only (`PokerNight.private`, `invited`): only the host, whoever
  runs the club and the invited know it exists. For everyone else it is a 404
  (`poker_store.knows()`, asked in `control/poker.get_night()`), it has no
  link or QR code, and it stays out of the tables, the records and the admin's
  activity after it closes too. The invited get a notification
  (`push.poker_invite()`) and answer; whoever runs the night can answer for
  them.
- `poker_stats.records()`: the poker records on the Poker page (wins, best
  Elo ever, biggest field won, nights; the money ones for members only).
- An admin links a guest who made an account later (`/poker/<ref>/link/`,
  `poker.link_guest()`): the guest's place, actions and deal become the
  member's, so the tables and the Elo follow.
