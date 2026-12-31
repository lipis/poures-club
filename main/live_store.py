"""Live matches in the datastore: finding them, who may keep the score, who is
watching, the fans, and how one ends up as a normal match. The rules of the score
are in live_score.py, the pages in control/live.py.

Who does what:
- Anyone can watch, with or without an account. Whoever comes from outside for the team
  of a player (teams.py) does nothing else, so they are never the umpire.
- Any member of a club can open a match between two players of the Tennis club. Whoever
  writes a match down in the form can open it from there, with the sets so far, and so can
  whoever may change a match that is saved already (Lipis, 2026-12-30: "a possibility to
  convert it to the live match, like it's happening now").
- The two players, whoever opened it and whoever runs Tennis (its captain, the
  founders and the admins) can always keep the score, each from their own phone,
  also while there is an umpire. Whoever runs Tennis can put it right when it is over
  too, at any time (Lipis, 2026-12-27: "from my account, I should be able to control
  the whole thing, like undo, go back and everything, even if the match is over"), and
  the players for as long as they can fix any other match (config.EDIT_DAYS).
- While they play, any other player of the ranking helps with the score too, umpire or
  not, and nobody has to ask or to answer (Lipis, 2026-12-28: "let the ranked players
  easily take over the umpire's seat or help around ... they know"). When it ends is
  up to the others, until somebody has won it.
- The umpire's chair has one place. One of the two players is enough to say who sits
  in it (Lipis, 2026-12-27), and so is whoever runs Tennis (2026-12-28). They pick a
  member, whose phone rings and who has nothing to accept, or show the QR code of the
  chair, which also works for somebody without an account. And whoever is in the ranking
  sits in it by themselves, in the place of whoever is there too. The umpire can leave
  at any moment, or give the chair to somebody else in the same two ways. Its code
  changes with everybody who sits in it, so an old one opens nothing.
- Somebody who is there to count can forget to. After a while without a tap (SILENT)
  the stand starts a slow clap, which their phone claps too, and a notification brings
  them back to the box for the score by hand.
- Two phones never count the same point twice: a tap says which score it saw
  (`seen`), and one that saw an older score is refused. So is one that says again what
  somebody else has just said (live_score.already()), until they have read that and tap
  once more (`sure`). A tap sent again because the answer never came carries the same
  `mark`, and counts once.

When a match is over, the sets they finished are saved as a normal match, with
all that follows (Elo, notifications, the Slam). A tap after that changes the saved
one too, once they have stopped tapping (follow()). Without a finished set it stays
as it was counted, and counts for nothing.

One that nobody has touched for half an hour closes by itself, whatever the score
(Lipis, 2026-12-30: "if we forgot about it, close the match, whatever state it was
after 30 minutes of inactivity"). It is off the air, and nothing is saved yet: two who
count only the sets take longer than that for one. So the next tap of whoever keeps the
score puts it on again, and if there is none for STILL hours, it is over. One that they
never started is cancelled then: it is gone, and only the admins can still bring it back.

Whatever happens to a match besides the taps is in its `log`: that it closed, who put it on
again, how it ended. What closed or ended by itself with nobody to say how it went is
`unsettled`, and the admins follow it up (control/live_forgotten.py) until somebody writes
down the result, puts it right or says that it's fine (Lipis, 2026-12-30: "the games that are
auto canceled or auto finished ... to see what happened to follow up").

Whoever runs Tennis can delete any of them, on the air or long over (Lipis, 2026-12-30: "as a
leader ... why I cannot delete the live match?"), and the two players one without a finished set.
All that it counted for goes with it: the saved match, the Elo, the Slam and the bets. Only a
result that was there before it went live stays, as it was then. Nothing asks first, because it
isn't gone yet: for KEPT days it waits on the side (model.DeletedLive), and one tap of whoever
deleted it, or later of an admin, brings back everything. A saved match that somebody deletes in
its form takes its broadcast with it in the same way.

Whoever may put its score right can also put it on again once it is over (restart()): the
two players their own, for as long as they can fix it, and whoever runs Tennis any of them,
whenever it was. One that was only written down has never been live, and goes on in the
same way (convert()): its players can do it, and the admins.

Whoever watches and isn't in the Tennis club becomes a tennis fan (Lipis,
2026-12-27: "we're gonna start collecting fans"): a number, in the order they
came, and a ticket with it. Their browser remembers it in a signed cookie, and
their account once they sign in. Being a fan makes nobody a member of anything.

A demo (LiveMatch.demo) is a virtual match, for whoever runs Tennis to try all of this alone
(Lipis, 2026-12-31: "virtual matches using the real crew ... one match at the time", "enable the
virtual bets as well"). Two real players play the final of a Slam by themselves (live_demo.py),
for as many minutes as somebody has picked. It goes through the same code as any other, and these
keep it away from what is real:
- Only whoever runs Tennis sees it, demo_for(), and a real match comes first. It says what it is
  wherever it shows (LiveMatch.sign), and only the phone of whoever started it rings.
- It never becomes a saved match, so there is no Elo, ranking, record or Slam in it. The bets on
  it have a kind of their own (model.DemoSlip, model.DemoChipBet), and nobody owes anything.
- There is one at a time, and erase() takes all of it away: with the next one, when somebody
  deletes it, or by itself some hours later (close_forgotten()).
"""

import collections
from datetime import datetime
from datetime import timedelta
import math
import time
import uuid

import flask
from google.appengine.api import memcache
from google.appengine.ext import deferred
from google.appengine.ext import ndb
import itsdangerous

import club_notify
import clubs
import config
import live_demo
import live_score
import match_cache
import model
import push
import rating
import seasons
import slam_store
import slams
import task

LIST = 30  # how many finished ones the page lists
QUIET = timedelta(minutes=30)  # without a tap, and a match closes by itself
QUIET_DEMO = timedelta(minutes=2)
DECIDED = timedelta(minutes=15)  # and once somebody has won it, it ends
TELL_AFTER = timedelta(minutes=3)  # and a finished game: then it is really on
ENCORE = timedelta(minutes=3)  # the winner stays on Poures TV for so long
STILL = timedelta(hours=3)  # after the last tap, and nobody still plays: it is over
KEPT = timedelta(days=30)  # what was cancelled or deleted, and what the admins read of the rest
# Without a tap for so long whoever counts has forgotten to. It goes by what they count,
# None before the first point or game, and whoever counts the sets has all day.
SILENT = {
  None: timedelta(minutes=15),
  live_score.POINT: timedelta(minutes=4),
  live_score.GAME: timedelta(minutes=15),
}
SILENT_DEMO = timedelta(seconds=40)
FEW = 3  # taps in a row, and somebody really counts, and doesn't only put something right
LATELY = timedelta(minutes=10)  # whoever has tapped since then is helping
FOLLOW = 6  # seconds without a tap, and the saved match follows the live one
SURE = 20  # seconds after a set or the match is over: nobody has taken it back
MATCH_DELAY = timedelta(seconds=club_notify.MATCH_DELAY)  # and then everybody hears of it
PRESENT_SECONDS = 12  # a viewer who asked for news this recently is "here"
MAX_PRESENT = 1000  # viewers counted at once
MAX_CLAPS = 20  # of one phone in one go
ON_KEY = 'live:on'
CHAIR_KEY = 'live:chair:%s'  # when the umpire was last there
CLAPS_KEY = 'live:claps:%s:%d'  # the claps since that step
LAST_KEY = 'live:last'
SESSION = 'live'  # flask.session[SESSION]: the chair links this browser has opened
SEAT = 'live-seat'  # and the one it sat down with: an umpire without an account
FAN_COOKIE = 'fan'
FAN_DAYS = 400  # as long as browsers keep a cookie


###############################################################################
# Finding them
###############################################################################
def _opened():
  """The matches that aren't over, the newest first, a demo too. Every page asks (the header),
  so their ids stay in memcache until one starts or ends."""
  ids = memcache.get(ON_KEY)
  if ids is None:
    query = model.LiveMatch.query(model.LiveMatch.status.IN(['on', 'closed']))
    ids = [key.id() for key in query.fetch(keys_only=True)]
    memcache.set(ON_KEY, ids, time=3600)
  live_dbs = ndb.get_multi([ndb.Key(model.LiveMatch, live_id) for live_id in ids])
  return sorted(
    [live_db for live_db in live_dbs if live_db and live_db.is_open],
    key=lambda live_db: live_db.created,
    reverse=True,
  )


def open_ones():
  """The ones that aren't over: those that are on and those that closed by themselves."""
  return [live_db for live_db in _opened() if not live_db.demo]


def demo_for(user_db):
  """The demo that isn't over, for whoever runs Tennis, or None. Nobody else hears of one."""
  if not runs_club(user_db):
    return None
  return next((live_db for live_db in _opened() if live_db.demo), None)


def on():
  """The matches that are on now, the newest first."""
  return [live_db for live_db in open_ones() if live_db.status == 'on']


def on_channel():
  """The match that is on Poures TV (control/tv.py), the one with the most people in the stand,
  or None."""
  live_dbs = on()
  if len(live_dbs) < 2:
    return live_dbs[0] if live_dbs else None
  return max(live_dbs, key=lambda live_db: len(here(live_db)))


def closed():
  """Those that closed by themselves, for whoever may put them on again."""
  return [live_db for live_db in open_ones() if live_db.status == 'closed']


def forget():
  memcache.delete(ON_KEY)


def just_ended(now):
  """The match that ended a moment ago, for the channel. By its last tap: one that ended
  by itself, hours after they left, is no news."""
  live_id = memcache.get(LAST_KEY)
  live_db = model.LiveMatch.get_by_id(live_id) if live_id else None
  is_new = live_db and live_db.status == 'over' and now - live_db.ended < 2 * ENCORE
  return live_db if is_new else None


def finished():
  query = model.LiveMatch.query().order(-model.LiveMatch.created)
  return [db for db in query.fetch(LIST) if db.status == 'over' and not db.demo]


def demo():
  return model.LiveMatch.query(model.LiveMatch.demo == True).get()  # noqa: E712


def unsettled():
  """Those that closed or ended by themselves, and wait for somebody to follow them up."""
  return model.LiveMatch.query(model.LiveMatch.unsettled == True).fetch()  # noqa: E712


def by_themselves(now):
  """Those, however old, and whatever else has closed or ended by itself lately (KEPT), the
  newest first."""
  lately = model.LiveMatch.query(model.LiveMatch.created > now - KEPT).fetch()
  found = {live_db.key: live_db for live_db in [*unsettled(), *lately]}
  return sorted(
    [db for db in found.values() if any(one['by'] is None for one in db.log)],
    key=lambda live_db: live_db.created,
    reverse=True,
  )


def by_ref(ref):
  """The match of an address: its number, or the secret link of the demo. One that was
  cancelled has none."""
  if ref.startswith('demo-'):
    live_db = demo()
    return live_db if live_db and live_db.ref == ref else None
  number = number_in(ref)
  live_db = model.LiveMatch.get_by_id(number) if number else None
  is_there = live_db and not live_db.demo and live_db.status != 'cancelled'
  return live_db if is_there else None


def number_in(ref):
  return int(ref) if ref.isdecimal() and len(ref) < 10 else 0


def deleted_at(ref):
  """The one that somebody has deleted from this address (delete()), or None."""
  number = number_in(ref)
  return model.DeletedLive.get_by_id(number) if number else None


def score_of(live_db, now=None, chance=None):
  """The match as it is. Only a demo has taps that haven't happened yet."""
  return live_score.replay(live_db.actions, now if live_db.demo else None, chance)


def version(live_db, now):
  """Changes with everything there is to see: every tap, and a demo as it goes on. A match
  that closes by itself keeps its step, so a phone that hasn't heard of it yet can still
  tap."""
  taps = live_score.live_actions(live_db.actions, now) if live_db.demo else live_db.actions
  is_closed = '.closed' if live_db.status == 'closed' else ''
  return '%d.%d%s' % (live_db.step, len(taps), is_closed)


def so_far(live_db, now):
  """The taps that have happened. Of a demo that is all it keeps once somebody taps: from
  there on they play it, not the match itself."""
  until = live_score.stamp(now)
  return [action for action in live_db.actions if not live_db.demo or action['at'] <= until]


def of_players(player_keys):
  """The match these two have on right now, if any, or the one that they forgot."""
  for live_db in open_ones():
    if set(live_db.player_keys) == set(player_keys):
      return live_db
  return None


###############################################################################
# Who may do what
###############################################################################
def is_member(user_db):
  """An active member of any club: a fan with an account isn't one."""
  return bool(
    user_db and user_db.key and user_db.active and (user_db.admin or user_db.club_tags_keys())
  )


def only_watches(user_db):
  """From outside, for somebody's team (teams.py)."""
  return bool(user_db and user_db.outsider)


def runs_club(user_db):
  return bool(user_db and user_db.active and (user_db.admin or clubs.runs(user_db, clubs.TENNIS)))


def in_charge(user_db, live_db):
  """Can always keep the score, and end the match. When it is over that is putting it
  right, and the players can as with any other match (match_my.can_change_match)."""
  if not user_db or not user_db.key or not user_db.active:
    return False
  if live_db.demo or runs_club(user_db):
    return runs_club(user_db)
  if user_db.key not in [live_db.user_key] + live_db.player_keys:
    return False
  return live_db.is_open or (user_db.is_player and is_recent(live_db))


def can_help(user_db, live_db):
  """Any other player of the ranking, while they play: they know how to count, so they do,
  or take the chair."""
  if live_db.status != 'on' or live_db.demo or not is_member(user_db) or only_watches(user_db):
    return False
  return user_db.is_player and user_db.key not in live_db.player_keys


def is_recent(live_db):
  """It ended in the last config.EDIT_DAYS days, that day included."""
  day = slam_store.local_date(live_db.ended)
  return day > slam_store.today() - timedelta(config.EDIT_DAYS)


def is_umpire(user_db, live_db):
  """In the chair, on this phone."""
  if live_db.umpire_key:
    return bool(user_db and user_db.key == live_db.umpire_key)
  has_seat = bool(live_db.token) and live_db.token == flask.session.get(SEAT)
  return bool(live_db.umpire and has_seat and not only_watches(user_db))


def can_appoint(user_db, live_db):
  """Says who sits in the umpire's chair: one of the two players, whoever runs Tennis, and
  the umpire, who gives it to somebody else."""
  if not live_db.is_open:
    return False
  if live_db.demo or runs_club(user_db):
    return runs_club(user_db)
  is_theirs = user_db and user_db.active and user_db.key in live_db.player_keys
  return bool(is_theirs) or is_umpire(user_db, live_db)


def can_sit(user_db, live_db):
  """Can take the chair, from whoever is in it too: somebody who may give it has shown them
  its QR code, or they are in the ranking."""
  if not live_db.is_open or only_watches(user_db) or is_umpire(user_db, live_db):
    return False
  if user_db and user_db.key in live_db.player_keys:
    return False
  if has_link(live_db) or can_help(user_db, live_db):
    return True
  return live_db.demo and not live_db.has_umpire and runs_club(user_db)


def who_sits(live_db):
  """Whoever is in the chair, or '': a button that puts somebody else in it says whom it saw
  there."""
  if live_db.umpire_key:
    return 'u%d' % live_db.umpire_key.id()
  return 'chair:' + live_db.umpire if live_db.umpire else ''


def can_tap(user_db, live_db):
  return keeps(user_db, live_db) or can_help(user_db, live_db)


def keeps(user_db, live_db):
  """Can always keep the score, and so can end the match and put it on again: whoever is in
  charge, and the umpire until it is over."""
  if in_charge(user_db, live_db):
    return True
  return live_db.is_open and is_umpire(user_db, live_db)


def can_save(user_db, live_db):
  """Can end the match as it stands. Whoever only helps can once somebody has won it."""
  if keeps(user_db, live_db):
    return True
  is_won = score_of(live_db, datetime.utcnow()).winner is not None
  return is_won and can_help(user_db, live_db)


def remember(live_db):
  """This browser holds the chair's link from now on."""
  held = [token for token in flask.session.get(SESSION) or [] if token != live_db.token]
  flask.session[SESSION] = (held + [live_db.token])[-5:]


def has_link(live_db):
  return bool(live_db.token) and live_db.token in (flask.session.get(SESSION) or [])


def by_key(by):
  """The member who tapped, out of the `by` of an action, or None."""
  return ndb.Key(model.User, int(by[1:])) if by and by.startswith('u') else None


def counter_key(live_db):
  """Whoever keeps the score of two others with nobody in the chair, or None when it is up to
  the two: somebody who helps and has made the last few taps, or else whoever opened the
  match, until there has been an umpire."""
  if live_db.demo or live_db.has_umpire:
    return None
  last = live_score.live_actions(live_db.actions)[-FEW:]
  bys = {None if action.get('chair') else action.get('by') for action in last}
  key = by_key(bys.pop()) if len(last) == FEW and len(bys) == 1 else None
  if key and key not in live_db.player_keys:
    return key
  if any(action.get('chair') for action in live_db.actions):
    return None
  return None if live_db.user_key in live_db.player_keys else live_db.user_key


def helpers(live_db, since=None):
  """The members who have counted, the last one first, besides the two players and whoever is
  in the chair."""
  found = {}
  for action in reversed(live_score.live_actions(live_db.actions)):
    if since and live_score.parse(action['at']) < since:
      break
    key = by_key(action.get('by'))
    if key and key not in [*live_db.player_keys, live_db.umpire_key]:
      found[key] = True
  return list(found)


def has_counter(live_db):
  """Somebody is there only to count, and so can forget to. The two players count when they
  change ends, whenever that is."""
  return live_db.demo or live_db.has_umpire or bool(counter_key(live_db))


def silent_at(live_db, score):
  """When whoever counts has been away for too long (SILENT), if nobody taps until then. None
  when there is nothing to wait for."""
  wait = SILENT.get(score.by)
  is_playing = live_db.status == 'on' and score.winner is None
  if not wait or not is_playing or not has_counter(live_db):
    return None
  if live_db.demo and not score.started:
    return None  # it says by itself when they serve
  last = max(at for at in (live_db.touched, live_db.created, score.at) if at)
  rest = timedelta(seconds=score.pause['seconds'] if score.pause else 0)
  return last + rest + (SILENT_DEMO if live_db.demo else wait)


###############################################################################
# Numbers: the live matches and the fans have one each, in the order they came
###############################################################################
def put_next(kind, **values):
  """A new one of this model, with the next number for its id."""
  last_db = kind.query().order(-kind.number).get()
  number = (last_db.number or 0) + 1 if last_db else 1
  while True:
    found = _put_number(kind, number, values)
    if found:
      return found
    number += 1


@ndb.transactional(xg=True)
def _put_number(kind, number, values):
  key = ndb.Key(kind, number)
  if key.get(use_cache=False):
    return None
  # That of a deleted match isn't free for as long as it can come back.
  if kind == model.LiveMatch and ndb.Key(model.DeletedLive, number).get(use_cache=False):
    return None
  db = kind(key=key, number=number, **values)
  db.put()
  return db


###############################################################################
# Opening one
###############################################################################
def new_token():
  return uuid.uuid4().hex[:12]


def slam_due(player_keys, prefer=None, match_id=None):
  """The Slam place a match of these two would count for, or the one that a saved match does:
  {'id', 'name', 'round', 'final', 'look'} or None."""
  pair = {key.id() for key in player_keys}
  for slam_db, pairs, rounds, _linked in slam_store.for_match_form(match_id, prefer):
    for a, b, round_index in pairs:
      if {a, b} == pair:
        label, blanks = slams.round_label(rounds, round_index)
        return {
          'id': slam_db.key.id(),
          'name': slam_db.name,
          'round': [label, blanks],
          'final': label == 'Final',
          'look': slam_store.look_of(slam_db),
        }
  return None


def set_chance(player_keys):
  """The first one's chance to win a set, by their Elo now."""
  mine, theirs = [db.elo if db else 0 for db in ndb.get_multi(player_keys)]
  return round(rating.probability(theirs, mine), 4)


def had(sets, now, is_on=True):
  """The tap that nobody makes (live_score.HAD), as an action. It says no `by`: whoever taps
  next has something new to say."""
  return {'kind': live_score.HAD, 'at': live_score.stamp(now), 'sets': list(sets), 'on': is_on}


def create(user_db, player_keys, surface, slam=None, sets=(0, 0), match_key=None):
  """Opens a match. When somebody else does, the two players hear about it. slam: what
  slam_due() says. sets: those that they have already, when they started a while ago.
  match_key: the saved match that goes on. Returns the one that is on."""
  now = datetime.utcnow()
  live_db = put_next(
    model.LiveMatch,
    user_key=user_db.key,
    player1_key=player_keys[0],
    player2_key=player_keys[1],
    surface=surface,
    token=new_token(),
    chance=set_chance(player_keys),
    slam=slam,
    match_key=match_key,
    actions=[dict(had(sets, now), n=1, surface=surface)] if any(sets) else [],
    touched=now,
  )
  first_db = first_of(live_db)
  if first_db.key != live_db.key:
    return first_db
  wait_for_quiet(live_db)
  if user_db.key not in player_keys:
    # A saved match may be on by mistake, and then it is off again at once.
    deferred.defer(push.live_opened, live_db.key, _countdown=60 if match_key else 0)
    wait_for_counter(live_db, score_of(live_db), live_db.touched)
  return live_db


def first_of(live_db):
  """Both players may open their match in the same second, or somebody taps twice. The first
  one stays."""
  forget()
  pair, match_key = set(live_db.player_keys), live_db.match_key
  same = [db for db in open_ones() if set(db.player_keys) == pair and db.match_key == match_key]
  first_db = min([live_db, *same], key=lambda db: db.number)
  if first_db.key != live_db.key:
    erase(live_db)
  return first_db


def convert(match_db, user_db):
  """A saved match that they still play: it goes on live, with the sets that it has. If it
  was live before, that one goes on. What is saved of it stays on the ranking, and the end
  brings it up to date."""
  live_db = match_db.live_key.get() if match_db.live_key else None
  if live_db:
    return restart(live_db, by_of(user_db))[0]
  keys = [match_db.player1_key, match_db.player2_key]
  live_db = create(
    user_db,
    keys,
    match_db.surface or 'hard',
    slam=slam_store.safely(slam_due, keys, None, match_db.key.id()),
    sets=(match_db.player1_sets, match_db.player2_sets),
    match_key=match_db.key,
  )
  match_db.live_key = live_db.key
  match_db.put()
  return live_db


def create_demo(user_db, player_keys, look, length):
  """A match of these two that plays itself, in the place of the demo before it: the final on the
  court of that look (live_demo.COURTS), as long as one of live_demo.LENGTHS."""
  old_db, now = demo(), datetime.utcnow()
  slam, surface = demo_court(look, old_db.surface if old_db else seasons.HARD)
  # Close enough, whatever their Elo says: a one-sided match shows little, and one worth
  # watching takes long to find.
  chance = min(max(set_chance(player_keys), 0.3), 0.7)
  live_db = model.LiveMatch(
    user_key=user_db.key,
    player1_key=player_keys[0],
    player2_key=player_keys[1],
    surface=surface,
    slam=slam,
    token=old_db.token if old_db else new_token(),
    demo=True,
    length=length,
    chance=chance,
    actions=live_demo.good_match(now, chance, int(now.timestamp()), length),
    touched=now,
  )
  if old_db:
    erase(old_db)
  live_db.put()
  forget()
  tell_ahead(live_db, now)
  return live_db


def erase(live_db):
  """As if it never happened, and for good: one that is there twice, a demo with whatever is on
  it, or what was cancelled a long time ago."""
  keys = [live_db.key, ndb.Key(model.LiveCrowd, live_db.key.id())]
  if live_db.demo:
    for kind in (model.DemoSlip, model.DemoChipBet):
      keys += kind.query().fetch(keys_only=True)
  ndb.delete_multi(keys)
  forget()


###############################################################################
# Changing one
###############################################################################
def change(live_key, fn, by):
  """Runs fn(live_db) on the match as it is in the datastore now, and saves it
  unless fn returns an error. Somebody is there (by_of()), so one that had closed by itself
  is on again. Returns (live_db, error)."""
  live_db, error = _change(live_key, fn, by)
  if not error and live_db.status == 'on':
    wait_for_quiet(live_db)
  return live_db, error


@ndb.transactional()
def _change(live_key, fn, by):
  live_db = live_key.get(use_cache=False)
  if not live_db:
    return None, 'gone'
  status, taps = live_db.status, len(live_db.actions)
  error = fn(live_db)
  if error:
    return live_db, error
  if live_db.status == 'closed':
    live_db.status = 'on'
  if live_db.status != status:
    happened(live_db, 'on', by, after=taps)
  elif live_db.unsettled:
    # It had ended by itself, and somebody corrects its score.
    happened(live_db, 'fixed', by, after=taps)
  live_db.step = (live_db.step or 0) + 1
  live_db.touched = datetime.utcnow()
  live_db.put()
  return live_db, None


def happened(live_db, what, by=None, after=None, **more):
  """Notes in its log what isn't a tap. by: who did it (by_of()), and None when it happened by
  itself: then it waits for somebody to say how it went. after: how many taps there were by
  then, all of them if it doesn't say."""
  one = {
    'what': what,
    'at': live_score.stamp(datetime.utcnow()),
    'by': by,
    'after': len(live_db.actions) if after is None else after,
  }
  live_db.log = [*live_db.log, {**one, **more}]
  live_db.unsettled = by is None


def by_of(user_db):
  """Who taps, as the actions keep it: an umpire without an account is 'chair'."""
  return 'u%d' % user_db.key.id() if user_db else 'chair'


# What comes with a tap, whatever it says: who taps (by_of()), the step of the match that they
# see, the one that they were told of somebody else's tap on, and a mark of its own.
Press = collections.namedtuple('Press', 'by seen sure mark')


def changed(live_db, fn, by):
  """change() for a tap that may come twice: the second time it is no error."""
  live_db, error = change(live_db.key, fn, by)
  return live_db, None if error == 'again' else error


def refused(live_db, actions, kind, press, now):
  """Why a tap doesn't count, whatever it is, or None: it has already ('again', when its
  answer got lost on the way), somebody else has just said the same (live_score.Already) and
  they don't know it, or their phone hasn't seen the last one ('moved')."""
  marks = [mark for one in live_db.actions for mark in [one.get('tap'), *one.get('marks', [])]]
  if press.mark and press.mark in marks:
    return 'again'
  already = live_score.already(actions, kind, press.by, now)
  if already and press.sure != live_db.step:
    return already
  return None if press.seen == live_db.step else 'moved'


def tap(live_db, kind, press, user_db, **values):
  """One tap on the score. Returns (live_db, error)."""
  now = datetime.utcnow()

  def fn(live_db):
    actions = so_far(live_db, now)
    error = refused(live_db, actions, kind, press, now)
    if error:
      return error
    action = {
      'n': len(actions) + 1,
      'kind': kind,
      # Afterwards somebody only puts it right, and the clocks stay where they stopped.
      'at': live_score.stamp(now if live_db.is_open else live_db.ended),
      'by': press.by,
      'tap': press.mark,
      **values,
    }
    if is_umpire(user_db, live_db):
      action['chair'] = True
    error = live_score.check(live_score.replay(actions), kind, action)
    if not error:
      live_db.actions = actions + [action]
    return error

  live_db, error = changed(live_db, fn, press.by)
  if not error:
    followed(live_db, now)
  return live_db, error


def still_here(live_db, by):
  """Whoever counts has forgotten nothing: they wait from now."""
  live_db, error = change(live_db.key, lambda live_db: None if live_db.is_open else 'over', by)
  if not error:
    followed(live_db, datetime.utcnow())
  return live_db, error


def undo(live_db, press, redo=False):
  """Takes back the last tap, whoever made it. redo: puts back the one that was taken
  back last. Returns (live_db, error)."""
  now, kind = datetime.utcnow(), live_score.REDO if redo else live_score.UNDO

  def fn(live_db):
    actions = [dict(action) for action in so_far(live_db, now)]
    error = refused(live_db, actions, kind, press, now)
    if error:
      return error
    action = live_score.redo(actions) if redo else live_score.undo(actions)
    if not action:
      return 'no-redo' if redo else 'no-undo'
    action['back'] = None if redo else [press.by, live_score.stamp(now)]
    action['marks'] = [*action.get('marks', []), press.mark]
    live_db.actions = actions

  live_db, error = changed(live_db, fn, press.by)
  if not error:
    followed(live_db, now)
  return live_db, error


def followed(live_db, now):
  """What comes after a tap that counted."""
  if live_db.status == 'on':
    score = score_of(live_db, now)
    tell_if_on(live_db, score, now)
    tell_followers(live_db, score)
    wait_for_counter(live_db, score, now)
  elif live_db.match_key:
    deferred.defer(follow, live_db.key, live_db.step, _countdown=FOLLOW)


def wait_for_counter(live_db, score, now):
  """Whoever counts hears from us if nobody taps until then. Every tap has a task of its own,
  and only the one of the last tap has something to say."""
  until = silent_at(live_db, score)
  if until and not live_db.demo:
    seconds = max(0, int((until - now).total_seconds()))
    deferred.defer(call_counter, live_db.key, live_db.step, _countdown=seconds)


def call_counter(live_key, step):
  live_db = live_key.get(use_cache=False)
  if not live_db or live_db.step != step:
    return
  until = silent_at(live_db, score_of(live_db))
  if until and until - datetime.utcnow() < timedelta(seconds=5):
    push.live_silent(live_key)


def play_on(live_db, by):
  """A demo that somebody has taken over plays itself again from here."""
  now = datetime.utcnow()

  def fn(live_db):
    actions = so_far(live_db, now)
    if live_score.replay(actions).winner is not None:
      return 'over'
    live_db.actions = rest_of(live_db, actions, now)

  live_db, error = change(live_db.key, fn, by)
  if not error:
    tell_ahead(live_db, now)
  return live_db, error


def rest_of(live_db, actions, now):
  """The taps of a demo that has these so far, up to its end."""
  length = live_demo.LENGTHS.get(live_db.length)
  seed, pace = int(now.timestamp()), length.pace if length else 1
  return live_demo.play(now, live_db.chance, seed, actions, pace)


def seat(live_db, umpire_key=None, name=''):
  """Who is in the chair from now on, in the place of whoever was: a member, only a name, or
  nobody. The old link of the chair opens nothing any more."""
  live_db.umpire_key, live_db.umpire = umpire_key, name
  if not live_db.demo:
    live_db.token = new_token()


def appoint(live_db, umpire_db, user_db):
  """Somebody who may (can_appoint()) puts a member in the umpire's chair. They hear about it,
  unless they did it themselves, and that is all: they have nothing to accept. Picked again,
  their phone rings again."""

  def fn(live_db):
    if not live_db.is_open:
      return 'over'
    if live_db.umpire_key == umpire_db.key:
      return 'again'
    seat(live_db, umpire_db.key)

  live_db, error = changed(live_db, fn, by_of(user_db))
  if not error:
    seated(live_db)
    if not live_db.demo and not (user_db and user_db.key == umpire_db.key):
      deferred.defer(push.live_umpire, live_db.key)
  return live_db, error


def sit(live_db, user_db, name='', instead=None):
  """Somebody who may (can_sit()) takes the chair. instead: whoever was in it when they
  tapped (who_sits()), and if somebody else has sat down since, they hear that first."""

  def fn(live_db):
    if not live_db.is_open:
      return 'over'
    if is_umpire(user_db, live_db):
      return 'again'
    if not can_sit(user_db, live_db):
      return 'taken'
    if instead is not None and live_db.has_umpire and instead != who_sits(live_db):
      return live_score.Already(who_sits(live_db), 'sit', None)
    seat(live_db, user_db.key if user_db else None, '' if user_db else name)

  live_db, error = changed(live_db, fn, by_of(user_db))
  if not error:
    flask.session[SEAT] = live_db.token
    seated(live_db)
  return live_db, error


def seated(live_db):
  """Whoever counts from now on has as long as anybody else, and hasn't been seen yet."""
  now = datetime.utcnow()
  memcache.delete(CHAIR_KEY % live_db.key.id())
  wait_for_counter(live_db, score_of(live_db, now), now)


def set_surface(live_db, surface, by):
  def fn(live_db):
    live_db.surface = surface

  live_db, error = change(live_db.key, fn, by)
  if not error:
    followed(live_db, datetime.utcnow())
  return live_db, error


def demo_court(look, surface=None):
  """(the Slam, the surface) of a demo on the court of that look (live_demo.COURTS): it is
  the final there. The normal court keeps the surface."""
  if not look:
    return {}, surface
  day = slam_store.today()
  if look == seasons.FINALS:
    name = slam_store.finals_name(day.year)
  else:
    name = '%s %d' % (seasons.name_of(look), day.year + (day.month == 12))
  slam = {'id': None, 'name': name, 'round': ['Final', {}], 'final': True, 'look': look}
  return slam, live_demo.COURTS[look]


def move_demo(live_db, look, by):
  """A demo goes on on another court."""

  def fn(live_db):
    live_db.slam, live_db.surface = demo_court(look, live_db.surface)

  return change(live_db.key, fn, by)


def stand(live_db, by):
  """The chair is empty again."""
  return change(live_db.key, lambda live_db: seat(live_db) if live_db.is_open else 'over', by)


###############################################################################
# The end
###############################################################################
def finish(live_db, by=None, written=None, counts=None, slam_id=None):
  """The match is over: its finished sets become a normal match, logged by whoever ended it
  (by_of()), or opened it if it ended by itself. Without one it stays as it was counted.
  written: a Match, when somebody has written down by hand how it ended (written_down(),
  put_right()), also after it has ended by itself. counts: what they said about the Slam
  there, and slam_id: the one whose page they wrote it on. Returns (match_db, the Slam place
  it counted for, error)."""
  live_db = live_db.key.get(use_cache=False) or live_db
  # It has ended before, if they went on.
  match_db = live_db.match_key.get() if live_db.match_key else None
  was_open = live_db.is_open
  has_news = bool(match_db) and was_open and is_news(live_db, match_db, datetime.utcnow())
  if match_db and was_open and not written and not is_counted(live_db):
    # Somebody only put a saved match on: it is again what it was.
    match_db.live_key = None
    match_db.put()
    erase(live_db)
    if has_news:
      tell_saved(match_db)
    return match_db, None, None
  match_id = match_db.key.id() if match_db else model.Match.allocate_ids(size=1)[0]
  live_db, error = _finish(live_db.key, match_id, by, written)
  forget()
  if error:
    return None, None, error
  if was_open:
    if not live_db.demo:
      memcache.set(LAST_KEY, live_db.key.id(), time=int(ENCORE.total_seconds()))
    deferred.defer(push.live_over, live_db.key, _countdown=SURE)
  if not live_db.match_key:
    return None, None, None
  prefer = slam_id or (live_db.slam or {}).get('id')
  if match_db:
    if written and written.comments:
      match_db.comments = written.comments
      match_db.put()
    follow(live_db.key)
    if has_news:
      tell_saved(match_db)
    found = None if counts is None else count_for_slam(match_db, counts, prefer)
    return match_db, found, None
  score = score_of(live_db)
  mine, theirs = score.sets_won
  match_db = model.Match(
    id=match_id,
    user_key=by_key(by) or live_db.user_key,
    date=written.date if written else slam_store.local_date(score.started),
    player1_key=live_db.player1_key,
    player2_key=live_db.player2_key,
    player1_sets=mine,
    player2_sets=theirs,
    surface=live_db.surface,
    comments=written.comments if written else '',
    live_key=live_db.key,
  )
  match_db.put()
  tell_saved(match_db)
  task.task_calculate_day(match_db.date)
  counts = live_db.slam != {} if counts is None else counts
  return match_db, count_for_slam(match_db, counts, prefer), None


def count_for_slam(match_db, counts, prefer=None):
  """The Slam that these two meet in hears of their match, or that it was a friendly. counts:
  None leaves it as it was. Returns the place that it counts for."""
  return slam_store.safely(
    slam_store.match_saved, match_db, counts, delay=club_notify.MATCH_DELAY, prefer=prefer
  )


def is_counted(live_db):
  """Somebody has tapped a score, and hasn't only put the match on."""
  taps = live_score.live_actions(live_db.actions)
  return any(action['kind'] != live_score.HAD for action in taps)


def is_news(live_db, match_db, now):
  """Everybody hears of a saved match a little later, unless it is on by then. So they hear when
  it ends again: if the two have played since they saved it, or if it was on at that moment."""
  due = match_db.created + MATCH_DELAY
  if now < due:
    return False
  taps = live_score.live_actions(live_db.actions)
  since = [one for one in taps if live_score.parse(one['at']) > match_db.created]
  return any(one['kind'] != live_score.HAD for one in since) or live_db.touched < due


def tell_saved(match_db):
  club_notify.queue_match_logged(match_db)
  push.queue_club_match(match_db)


@ndb.transactional()
def _finish(live_key, match_id, by, written=None):
  live_db = live_key.get(use_cache=False)
  if not live_db or not (live_db.is_open or (written and has_no_end(live_db))):
    return live_db, 'over'
  is_late = not live_db.is_open
  now = datetime.utcnow()
  # What a demo would play from here on doesn't happen.
  actions = so_far(live_db, now)
  last = live_score.live_actions(actions)[-1:]
  if last and last[0]['kind'] == live_score.HAD:
    # Somebody put it on, and nobody has played since. It is what it was before, or what they
    # said that it was by then.
    actions = actions[: actions.index(last[0])]
    if live_score.replay(actions).sets_won != last[0]['sets']:
      actions = [*actions, dict(last[0], on=False)]
  score = live_score.replay(actions)
  if written:
    sets = sets_in(live_db, written)
    actions = [*actions, dict(had(sets, score.at or now, is_on=False), n=len(actions) + 1)]
    score = live_score.replay(actions)
    live_db.surface = written.surface
  live_db.actions = actions
  live_db.status = 'over'
  live_db.ended = score.at or live_db.touched or now
  live_db.step += 1
  if (score.sets or live_db.match_key) and not live_db.demo:
    live_db.match_key = ndb.Key(model.Match, match_id)
  if is_late:
    happened(live_db, 'fixed', by, match=match_id)
  else:
    happened(live_db, 'over', by, sets=score.sets_won)
  if score.winner is not None:
    live_db.unsettled = False  # nobody has to say how it went
  live_db.put()
  return live_db, None


def sets_in(live_db, match_db):
  """How many sets each has in a match that is saved, or written down by hand, in the order of
  the live one. None when somebody has given it to two others."""
  keys = [match_db.player1_key, match_db.player2_key]
  if set(keys) != set(live_db.player_keys):
    return None
  sets = dict(zip(keys, (match_db.player1_sets, match_db.player2_sets)))
  return [sets[key] for key in live_db.player_keys]


def days_of(live_db, now):
  """The dates that its result can have: when it was opened, and today if it isn't over."""
  return {slam_store.local_date(at) for at in [live_db.created] + [now] * live_db.is_open}


def has_no_end(live_db):
  """Nobody has said yet how it ended: they play, or it has closed or ended by itself."""
  is_left = live_db.status == 'over' and live_db.unsettled
  return not live_db.demo and (live_db.is_open or is_left)


def written_down(match_db, now, live_db=None):
  """The live match that somebody has just written down by hand, or None: the same two had one
  that nobody counts any more, or that nobody has counted to its end, and it can have ended
  like that. It counts once, also if it has ended by itself since. While somebody still counts
  it only the set that they are in can be over by now, and anything else is another match that
  the two have played that day. live_db: the one that an admin says it is, and then it doesn't
  matter what was counted, unless they play again by now."""
  keys = [match_db.player1_key, match_db.player2_key]
  if live_db and live_db.status != 'on':
    return live_db if has_no_end(live_db) and sets_in(live_db, match_db) else None
  for live_db in [of_players(keys), *unsettled()]:
    sets = sets_in(live_db, match_db) if live_db and has_no_end(live_db) else None
    if not sets or match_db.date not in days_of(live_db, now):
      continue
    score = score_of(live_db, now)
    is_left = live_db.status != 'on' or now - last_touch(live_db, score) > LATELY
    can_be = all(one >= other for one, other in zip(sets, score.sets_won))
    is_next = bool(score.sets) and sum(sets) - len(score.sets) <= 1
    if can_be and (is_left or is_next):
      return live_db
  return None


def follow(live_key, step=None):
  """The saved match says what the live one says, and the ranking and the Slam with it.
  step: only if nobody has tapped since. While no set is finished it stays as it was, and so
  does one that somebody has given to two others by hand."""
  club_notify.ensure_config()
  live_db = live_key.get(use_cache=False)
  if not live_db or live_db.status != 'over' or step not in (None, live_db.step):
    return
  match_db = live_db.match_key.get() if live_db.match_key else None
  score = score_of(live_db)
  if not match_db or not score.sets:
    return
  keys = [match_db.player1_key, match_db.player2_key]
  if set(keys) != set(live_db.player_keys):
    return
  sets = [score.sets_won[live_db.player_keys.index(key)] for key in keys]
  if [match_db.surface, match_db.player1_sets, match_db.player2_sets] == [live_db.surface, *sets]:
    return
  match_db.surface = live_db.surface
  match_db.player1_sets, match_db.player2_sets = sets
  match_db.put()
  task.task_calculate_day(match_db.date)
  slam_store.safely(slam_store.match_saved, match_db, None, delay=club_notify.MATCH_DELAY)


def restart(live_db, by, sets=None):
  """They still play: a match that is over, or that closed by itself, is on again from where
  it was. If somebody has won it, they play one more set. What was saved of it stays on the
  ranking, and the end brings it up to date. A demo plays itself again. sets: how many each
  has won by now, when somebody says it. by: whoever puts it on. Returns (live_db, error)."""
  now = datetime.utcnow()
  match_db = live_db.match_key.get() if live_db.match_key else None

  def fn(live_db):
    actions = so_far(live_db, now)
    score = live_score.replay(actions)
    # Somebody may have put the saved one right by hand since.
    saved = sets_in(live_db, match_db) if match_db and live_db.status == 'over' else None
    won = [max(by_now) for by_now in zip(score.sets_won, saved or (0, 0), sets or (0, 0))]
    if live_db.status == 'on' and won == score.sets_won:
      return 'again'
    if score.winner is not None or won != score.sets_won:
      actions = [*actions, dict(had(won, now), n=len(actions) + 1)]
    if live_db.demo:
      actions = rest_of(live_db, actions, now)
    live_db.actions = actions
    live_db.status = 'on'

  live_db, error = changed(live_db, fn, by)
  memcache.delete(LAST_KEY)
  forget()
  if not error and live_db:
    followed(live_db, now)
    if live_db.demo:
      tell_ahead(live_db, now)
  return live_db, error


###############################################################################
# The matches that everybody forgot
###############################################################################
def last_touch(live_db, score):
  """When somebody last did something. Nobody does in a demo that plays itself."""
  return max(at for at in (live_db.touched, live_db.created, score.at) if at)


def quiet_for(live_db, score):
  """How long it stays on without a tap."""
  if score.winner is not None:
    return DECIDED
  return QUIET_DEMO if live_db.demo else QUIET


def wait_for_quiet(live_db):
  """It closes by itself if nobody touches it for a while. Every change has a task of its own,
  and only the one of the last change finds something to do."""
  wait = quiet_for(live_db, score_of(live_db, datetime.utcnow()))
  deferred.defer(close_if_quiet, live_db.key, live_db.step, _countdown=int(wait.total_seconds()))


def close_if_quiet(live_key, step=None, now=None):
  """Nobody has touched it for a while (quiet_for()), so it goes off the air as it is, and its
  people hear about it. One that somebody has won is over. step: only if nobody has touched it
  since. Returns whether it has changed."""
  club_notify.ensure_config()
  now = now or datetime.utcnow()
  live_db = live_key.get(use_cache=False)
  if not live_db or live_db.status != 'on' or step not in (None, live_db.step):
    return False
  score = score_of(live_db, now)
  if now - last_touch(live_db, score) < quiet_for(live_db, score) - timedelta(seconds=5):
    return False
  if score.winner is not None:
    return finish(live_db)[2] is None
  if not _close(live_key, live_db.step):
    return False
  if score.started and not live_db.demo:
    _rang(live_key, push.live_closed(live_key))
  return True


@ndb.transactional()
def _close(live_key, step):
  live_db = live_key.get(use_cache=False)
  if not live_db or live_db.status != 'on' or live_db.step != step:
    return False
  live_db.status = 'closed'
  happened(live_db, 'closed')
  live_db.put()
  return True


@ndb.transactional()
def _rang(live_key, user_dbs):
  """Whose phone asked them if they still play, unless one of them has already answered."""
  live_db = live_key.get(use_cache=False)
  if live_db and live_db.status == 'closed':
    last = dict(live_db.log[-1], rang=[user_db.key.id() for user_db in user_dbs])
    live_db.log = [*live_db.log[:-1], last]
    live_db.put()


def is_empty(live_db, score):
  """They never started, and it isn't a saved match that somebody put on."""
  return not score.started and not live_db.match_key


def cancel(live_db, by=None):
  """One that they never started (is_empty()) is gone, but for the admins. by: whichever of them
  has done it. Returns whether it has changed."""
  is_done = _cancel(live_db.key, by)
  forget()
  return is_done


@ndb.transactional()
def _cancel(live_key, by):
  live_db = live_key.get(use_cache=False)
  if not live_db or not live_db.is_open:
    return False
  live_db.status = 'cancelled'
  live_db.ended = live_db.touched
  happened(live_db, 'cancelled', by)
  live_db.put()
  return True


def close_forgotten(now):
  """Every hour: a match that nobody has touched for so long that nobody still plays it
  (STILL) is over. What has a finished set is saved, and what never started is cancelled, and
  gone for good after KEPT. And whatever should have closed by itself does, if its task got
  lost. Returns (saved, cancelled)."""
  saved = cancelled = 0
  for live_db in model.LiveMatch.query(model.LiveMatch.status.IN(['on', 'closed'])).fetch():
    score = score_of(live_db, now)
    if now - last_touch(live_db, score) < STILL:
      is_won = close_if_quiet(live_db.key, now=now) and score.winner is not None
      saved += is_won and not live_db.demo
    elif live_db.demo:
      erase(live_db)
    elif is_empty(live_db, score):
      cancelled += cancel(live_db)
    else:
      saved += bool(finish(live_db)[0])
  for live_db in model.LiveMatch.query(model.LiveMatch.status == 'cancelled').fetch():
    if now - live_db.created > KEPT:
      erase(live_db)
  demo_db = demo()
  if demo_db and demo_db.status == 'over' and now - demo_db.ended > STILL:
    erase(demo_db)
  clear_deleted(now)
  return saved, cancelled


###############################################################################
# And how they went, when somebody says so later
###############################################################################
@ndb.transactional()
def settle(live_key, by, what='settled', **more):
  """One that ended by itself has nothing left to ask about: an admin says that it's fine, or
  somebody has written down how it went ('fixed', with the id of the `match`). Returns it, or
  None if it doesn't wait for that."""
  live_db = live_key.get(use_cache=False)
  if not live_db or not live_db.unsettled or live_db.is_open:
    return None
  happened(live_db, what, by, **more)
  live_db.put()
  return live_db


@ndb.transactional()
def unsettle(live_key):
  """The admin takes that back."""
  live_db = live_key.get(use_cache=False)
  if not live_db or not live_db.log or live_db.log[-1]['what'] != 'settled':
    return None
  live_db.log = live_db.log[:-1]
  live_db.unsettled = True
  live_db.put()
  return live_db


def answered(match_db, by, live_db=None):
  """A match that somebody has written down. If the two had opened one that day and it was
  cancelled, because nobody counted it, this is that one. live_db: the one that an admin says
  it is."""
  for one_db in unsettled():
    is_theirs = one_db.status == 'cancelled' and sets_in(one_db, match_db)
    is_that_day = match_db.date in days_of(one_db, one_db.created)
    is_that_one = live_db and one_db.key == live_db.key
    if is_that_one or (is_theirs and is_that_day):
      settle(one_db.key, by, 'fixed', match=match_db.key.id())


def put_right(match_db, by):
  """Somebody has changed a saved match by hand. If it was live, and that one closed or ended by
  itself, this is how it went, and the match isn't over once more later on, with the sets that
  were counted."""
  live_db = match_db.live_key.get(use_cache=False) if match_db.live_key else None
  if not live_db or not live_db.unsettled or live_db.match_key != match_db.key:
    return
  # They may have given it to two others.
  if live_db.is_open or sets_in(live_db, match_db):
    finish(live_db, by, match_db if sets_in(live_db, match_db) else None)
  else:
    settle(live_db.key, by, 'fixed', match=match_db.key.id())


###############################################################################
# Deleting one, and bringing it back
###############################################################################
def can_delete(user_db, live_db):
  """Whoever runs Tennis can delete any of them, whenever it was. The two players and whoever
  opened it can too, until there is a finished set: from then on it is for the ranking."""
  if runs_club(user_db):
    return True
  is_saved = live_db.match_key or score_of(live_db).sets
  return live_db.is_open and not is_saved and in_charge(user_db, live_db)


def live_of(match_db):
  """The live match that goes with a saved one, or None: somebody may have given that to two
  others by hand since."""
  live_db = match_db.live_key.get() if match_db.live_key else None
  is_that_one = live_db and live_db.match_key == match_db.key and sets_in(live_db, match_db)
  return live_db if is_that_one else None


def outlives(match_db, live_db):
  """A saved match that stays when its live one is deleted: somebody had written it down before
  that went on (convert()), or has given it to two others since."""
  return match_db.created < live_db.created or not sets_in(live_db, match_db)


def delete(live_db, by_db=None, with_match=False):
  """Takes it away from every page and every count, with the match that is saved of it, and
  keeps both aside as they are. One that outlives() it stays, and with_match takes that as well.
  by_db: who does it, None without an account. Returns its model.DeletedLive, None if it was
  gone already."""
  live_db = live_db.key.get(use_cache=False) or live_db
  match_db, live_id = live_db.match_key and live_db.match_key.get(), live_db.key.id()
  stays = bool(match_db) and not with_match and outlives(match_db, live_db)
  slam_db = slam_store.safely(slam_store.home_of, match_db.key.id()) if match_db else None
  fan_dbs = [fan_db for fan_db in fans() if live_id in fan_db.matches]
  deleted_db = _delete(
    live_db.key,
    match_db and match_db.key,
    stays,
    user_key=by_db and by_db.key,
    slam_id=slam_db and slam_db.key.id(),
    fans=[fan_db.number for fan_db in fan_dbs],
  )
  forget()
  if not deleted_db:
    return None
  for fan_db in fan_dbs:
    fan_db.matches = [match_id for match_id in fan_db.matches if match_id != live_id]
  ndb.put_multi(fan_dbs)
  if stays:
    let_go(match_db, live_db)
  elif match_db:
    match_cache.invalidate()
    task.task_calculate_day(match_db.date)
    slam_store.safely(slam_store.match_deleted, match_db.key.id(), delay=club_notify.MATCH_DELAY)
  return deleted_db


def let_go(match_db, live_db):
  """The saved match goes on without its live one, with the result that it had before. It keeps
  one that somebody has given it by hand since: that isn't what the live one brought."""
  brought = [score_of(live_db).sets_won, *[one['sets'] for one in live_db.log if 'sets' in one]]
  now, sets = datetime.utcnow(), sets_in(live_db, match_db)
  first = next(iter(live_db.actions), {})
  is_back = first.get('kind') == live_score.HAD and sets in brought and sets != first['sets']
  if is_back:
    before = dict(zip(live_db.player_keys, first['sets']))
    match_db.player1_sets, match_db.player2_sets = [
      before[key] for key in (match_db.player1_key, match_db.player2_key)
    ]
    match_db.surface = first.get('surface', match_db.surface)
  match_db.live_key = None
  match_db.put()
  if is_back:
    task.task_calculate_day(match_db.date)
    slam_store.safely(slam_store.match_saved, match_db, None, delay=club_notify.MATCH_DELAY)
  if live_db.is_open and is_news(live_db, match_db, now):
    tell_saved(match_db)


@ndb.transactional(xg=True)
def _delete(live_key, match_key, stays, **values):
  live_db = live_key.get(use_cache=False)
  if not live_db:
    return None
  crowd_key = ndb.Key(model.LiveCrowd, live_key.id())
  deleted_db = model.DeletedLive(
    id=live_key.id(),
    live=live_db,
    crowd=crowd_key.get(use_cache=False),
    match=match_key.get(use_cache=False) if match_key else None,
    stays=stays,
    **values,
  )
  deleted_db.put()
  ndb.delete_multi([live_key, crowd_key])
  if match_key and not stays:
    # Not as any other: its photos and what the two said wait for it where they are, and
    # nobody sees them without it (Match._post_delete_hook).
    ndb.get_context().delete(match_key).get_result()
  return deleted_db


def deleted(now):
  """The deleted ones that can still come back, the last one first."""
  created = model.DeletedLive.created
  return model.DeletedLive.query(created > now - KEPT).order(-created).fetch()


def days_left(deleted_db, now):
  return math.ceil((deleted_db.created + KEPT - now) / timedelta(days=1))


def restore(deleted_db):
  """Puts a deleted one back as it was, at the same address, with all that it counted for.
  Nobody hears of it again. Returns whether it was still gone."""
  live_db, match_db = deleted_db.live, deleted_db.match
  if match_db:
    match_db.put()
  if not _restore(deleted_db.key):
    return False
  forget()
  if live_db.status == 'on':
    wait_for_quiet(live_db)
  fan_dbs = ndb.get_multi([ndb.Key(model.Fan, number) for number in deleted_db.fans])
  for fan_db in filter(None, fan_dbs):
    fan_db.matches = sorted({*fan_db.matches, live_db.key.id()})
    fan_db.put()
  if match_db:
    task.task_calculate_day(match_db.date)
  if deleted_db.slam_id:
    slam_store.safely(slam_store.match_saved, match_db, True, delay=None, prefer=deleted_db.slam_id)
  return True


@ndb.transactional(xg=True)
def _restore(deleted_key):
  deleted_db = deleted_key.get(use_cache=False)
  if not deleted_db:  # a second tap: it's back already
    return False
  ndb.put_multi([db for db in (deleted_db.live, deleted_db.crowd) if db])
  deleted_key.delete()
  return True


def clear_deleted(now):
  """Lets go of what was deleted more than KEPT ago, and now with the photos of its match. Never
  of a match that is there."""
  created = model.DeletedLive.created
  deleted_dbs = model.DeletedLive.query(created <= now - KEPT).fetch()
  match_keys = [db.match.key for db in deleted_dbs if db.match and not db.stays]
  ndb.delete_multi([key for key in match_keys if not key.get(use_cache=False)])
  ndb.delete_multi([db.key for db in deleted_dbs])


###############################################################################
# Everybody hears that it is on
###############################################################################
def tell_if_on(live_db, score, now):
  """Once, when a match is really being played, not only opened. And whoever isn't watching
  hears once more, when there is one set left and it decides everything."""
  if live_db.demo or not score.started or now - score.started < TELL_AFTER:
    return
  is_new = not live_db.told and bool(score.sets or any(score.games)) and _told(live_db.key)
  is_last = score.winner is None and score.sets_won == [score.to_win - 1] * 2
  # In memcache only: at the worst somebody hears it twice.
  is_last = is_last and memcache.add('live:last-set:%s' % live_db.key.id(), 1, time=24 * 3600)
  if is_new or is_last:
    deferred.defer(push.live_match, live_db.key)


def tell_followers(live_db, score, at=None):
  """Whoever follows this one on Poures TV (tv_follows.py) hears of every set, and of the end as
  soon as somebody has won, a little later. at: when that is, in a demo."""
  when = {'_eta': at + timedelta(seconds=SURE)} if at else {'_countdown': SURE}
  number, is_last = len(score.sets), score.sets_won == [score.to_win - 1] * 2
  if score.winner is not None:
    deferred.defer(push.live_over, live_db.key, **when)
  elif not number or (is_last and not live_db.demo):
    return  # they hear from tell_if_on() that the last one begins
  elif memcache.add(_set_key(live_db, number), 1, time=24 * 3600):
    deferred.defer(push.live_set, live_db.key, number, **when)


def _set_key(live_db, number):
  return 'live:set:%s:%d' % (live_db.key.id(), number)


def set_goes_on(live_db, number):
  """Somebody has taken back the end of that set. They hear of it when it is really over."""
  memcache.delete(_set_key(live_db, number))


def tell_ahead(live_db, now):
  """The same in a demo. It has no taps to wait for: whatever happens in it is known by now. And
  whoever started it hears that it is on, once they have played a game, and that one set is left
  (tell_if_on())."""
  score, games, sets = live_score.Score(), 0, 0
  for action in live_score.live_actions(live_db.actions):
    score.apply(action)
    at, now_games, now_sets = live_score.parse(action['at']), score.all_games(), len(score.sets)
    if at > now:
      is_last = now_sets > sets and score.sets_won == [score.to_win - 1] * 2
      if now_games > games == 0 or is_last:
        deferred.defer(push.live_match, live_db.key, _eta=at + timedelta(seconds=SURE))
      if now_sets > sets:
        tell_followers(live_db, score, at)
    games, sets = now_games, now_sets


@ndb.transactional()
def _told(live_key):
  live_db = live_key.get(use_cache=False)
  if not live_db or live_db.told:
    return False
  live_db.told = True
  live_db.put()
  return True


###############################################################################
# Who is watching
###############################################################################
def here(live_db, viewer=None, now=None):
  """Who has the page open: {'u<user id>', 'f<fan number>' or 'v:<any text>'}.
  With `viewer`, notes that they do."""
  key = 'live:here:%s' % live_db.key.id()
  seconds = now or time.time()
  seen = memcache.get(key) or {}
  if viewer and (viewer in seen or len(seen) < MAX_PRESENT):
    seen[viewer] = seconds
  seen = {who: at for who, at in seen.items() if seconds - at <= PRESENT_SECONDS}
  if viewer:
    memcache.set(key, seen, time=300)
  return set(seen)


def pulse(live_db, is_in_chair=False, now=None):
  """What else goes on around the court: {'claps': how many times the stand has clapped since
  the last tap, 'chair': the umpire has the page open}. With `is_in_chair`, notes that they
  do."""
  claps_key, chair_key = CLAPS_KEY % (live_db.key.id(), live_db.step), CHAIR_KEY % live_db.key.id()
  seconds = now or time.time()
  if is_in_chair:
    memcache.set(chair_key, seconds, time=300)
  found = memcache.get_multi([claps_key, chair_key])
  seen_at = seconds if is_in_chair else found.get(chair_key)
  return {
    'claps': int(found.get(claps_key) or 0),
    'chair': bool(seen_at) and seconds - seen_at <= PRESENT_SECONDS,
  }


def clap(live_db, times):
  """The slow clap of the stand, for whoever has forgotten to count. All of it, from every
  phone. The next tap ends it."""
  times = min(max(times, 0), MAX_CLAPS)
  key = CLAPS_KEY % (live_db.key.id(), live_db.step)
  memcache.add(key, 0, time=3600)
  return memcache.incr(key, times) if times else pulse(live_db)['claps']


def crowd(live_db):
  return model.LiveCrowd.get_by_id(live_db.key.id()) or model.LiveCrowd(id=live_db.key.id())


@ndb.transactional()
def count_view(live_key, viewer=None, at_once=0):
  """Somebody opened the match: one more view, and one more in the stand if it was
  on. Returns the LiveCrowd."""
  crowd_key = ndb.Key(model.LiveCrowd, live_key.id())
  crowd_db = crowd_key.get(use_cache=False) or model.LiveCrowd(key=crowd_key)
  crowd_db.views += 1
  crowd_db.peak = max(crowd_db.peak, at_once)
  if viewer and viewer not in crowd_db.people:
    crowd_db.people = crowd_db.people + [viewer]
  crowd_db.put()
  return crowd_db


def watched(match_db, user_db):
  """Was this member or fan there while a saved match was live? In the stand, in the
  umpire's chair or keeping the score. Whoever watched without an account counts
  once they sign in with their ticket."""
  live_db = match_db.live_key.get() if match_db.live_key else None
  if not live_db or not user_db or not user_db.key:
    return False
  if user_db.key in (live_db.user_key, live_db.umpire_key):
    return True
  people = crowd(live_db).people
  return 'u%d' % user_db.key.id() in people or bool(user_db.fan and 'f%d' % user_db.fan in people)


###############################################################################
# The fans
###############################################################################
def fans():
  """All of them, by number."""
  return model.Fan.query().order(model.Fan.number).fetch()


def fan_count():
  return model.Fan.query().count()


def _signer():
  return itsdangerous.URLSafeSerializer(flask.current_app.secret_key, salt=FAN_COOKIE)


def cookie_fan():
  """The fan this browser remembers."""
  try:
    number = _signer().loads(flask.request.cookies.get(FAN_COOKIE) or '')
  except itsdangerous.BadData:
    return None
  return model.Fan.get_by_id(number) if isinstance(number, int) else None


def set_fan_cookie(response, fan_db):
  response.set_cookie(
    FAN_COOKIE,
    _signer().dumps(fan_db.number),
    max_age=FAN_DAYS * 24 * 3600,
    httponly=True,
    samesite='Lax',
    secure=flask.request.is_secure,
  )


def my_fan(user_db):
  """The fan on this side of the screen: by account, then by what the browser
  remembers, unless that one is somebody else's by now."""
  if user_db and user_db.fan:
    return model.Fan.get_by_id(user_db.fan)
  fan_db = cookie_fan()
  if user_db and fan_db and fan_db.user_key not in (None, user_db.key):
    return None
  return fan_db


def fan_for(user_db, live_db):
  """The fan who watches this match, a new one if it is their first time. None for
  the Tennis club's own people and in a demo. A match that is over makes no new
  fans: the ticket is for whoever was there."""
  if live_db.demo or (user_db and user_db.is_player):
    return None
  is_on = live_db.status == 'on'
  fan_db = my_fan(user_db) or (put_next(model.Fan) if is_on else None)
  if not fan_db:
    return None
  if user_db and not fan_db.user_key:
    fan_db.user_key = user_db.key
    user_db.fan = fan_db.number
    user_db.put()
  if is_on and live_db.key.id() not in fan_db.matches:
    fan_db.matches = fan_db.matches + [live_db.key.id()]
  fan_db.seen = datetime.utcnow()
  fan_db.put()
  return fan_db
