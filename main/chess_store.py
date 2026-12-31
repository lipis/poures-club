"""The Poures Chess Tour and its World Championship in the datastore: the members in the
standings, who has the title, who may do what, the draw, the results, and the games that the
site finds on chess.com by itself.

The rules are plain Python, in chess_tour.py (the points of the year) and chess_title.py (the
draw and the matches). The pages are in control/chess_tour.py, the room of the arbiter in
control/chess_arbiter.py and the notifications in chess_notify.py. Times are kept in UTC and
shown in Athens time (slam_store.to_local).

A championship is saved the first time that something about it is not what the standings say.
Until then its page shows what they say (of_year())."""

import collections
import contextlib
import contextvars
from datetime import UTC
from datetime import datetime
from datetime import timedelta
import functools
import random

import flask
from google.appengine.api import memcache
from google.appengine.ext import deferred
from google.appengine.ext import ndb

import branches
import chess_club
import chess_games
import chess_title
import chess_tour
import club_elo
import clubs
import model
from once import once
import slam_store

CACHE_KEY = 'chess-titles:v1'
LIVE_KEY = 'chess-live:%s'  # {match: the games being played}, as chess.com said last
LIVE_SECONDS = 3 * 60 * 60  # and for longer than an hour, when nobody looks (cron)
LOOK_KEY = 'chess-look:%s'
LOOK_SECONDS = 60  # chess.com is asked once in so many, however many are watching

DEMO = 'demo'
SOON = 20  # seconds to a draw that begins now: every open page asks for news before that
MOST_BACK = 12  # changes of the arbiter that can be taken back

# Where a championship is. Nothing of it is saved: the draw is a matter of the clock.
FIELD, COUNTDOWN, DRAW, PLAYING, OVER = 'field', 'countdown', 'draw', 'playing', 'over'

# What a change keeps of before (model.ChessChampionship.past).
KEPT = (
  'champion_id declined added draw draw_at opened games ignored rulings winner_id finished log'
).split()


###############################################################################
# The players and the standings
###############################################################################
# The members and the championships, for as long as known() lasts.
_known = contextvars.ContextVar('chess_known', default=None)


@contextlib.contextmanager
def known():
  """The members and the championships are looked up once for all of this: in the middle of a
  change the datastore answers no such question."""
  token = _known.set((players(), everything()))
  try:
    yield
  finally:
    _known.reset(token)


def players():
  """{chess.com name in lower case: member} of the Chess club, once in a request."""

  def find():
    return {
      handle.lower(): user_db for handle, _, user_db in chess_club.handles(club_elo.chess_members())
    }

  if _known.get():
    return _known.get()[0]
  if not flask.has_request_context():
    return find()
  if 'chess_players' not in flask.g:
    flask.g.chess_players = find()
  return flask.g.chess_players


def by_id():
  """{id: member} of the same ones: whoever can play."""
  return {user_db.key.id(): user_db for user_db in players().values()}


@functools.lru_cache(maxsize=32)
def _standings(year, names):
  return chess_tour.standings(chess_club.all_rated(names), year)


@functools.lru_cache(maxsize=32)
def _events(year, names):
  return chess_tour.events(chess_club.all_rated(names), year)


@functools.lru_cache(maxsize=32)
def _leader(names, until):
  return chess_club.leader(names, until)


@functools.lru_cache(maxsize=32)
def _elos(names):
  rated = chess_club.elo(chess_club.all_rated(names), names)
  return {name: row['elo'] for name, row in rated.items()}


def forget_games():
  """For the tests: a new version of the site has the new games."""
  for found in (_standings, _events, _leader, _elos):
    found.cache_clear()


def standings(year):
  """The rows of a tour with the member of each, as in chess_tour.number(): the World Champion
  is in it without a place."""
  members = players()
  title_db = of_year(year)
  # Once it is drawn, whoever defended the title in it. Until then, whoever would.
  champion_id = title_db.draw['champion'] if title_db.draw else champion_of(title_db)
  names = {user_db.key.id(): name for name, user_db in members.items()}
  rows = _standings(year, tuple(sorted(members)))
  return [
    dict(row, member=members[row['player']])
    for row in chess_tour.number(rows, names.get(champion_id))
  ]


def order(year):
  """Ids of the players of a tour, best first."""
  members = players()
  return [members[row['player']].key.id() for row in _standings(year, tuple(sorted(members)))]


def events(year):
  """The tournaments of a tour (chess_tour.events) with the member of each row."""
  members = players()
  return [
    dict(event, rows=[dict(row, member=members[row['player']]) for row in event['rows']])
    for event in _events(year, tuple(sorted(members)))
  ]


def elos():
  """{id: Elo in the club} of whoever has finished a daily game."""
  members = players()
  return {members[name].key.id(): elo for name, elo in _elos(tuple(sorted(members))).items()}


###############################################################################
# Reading
###############################################################################
def forget():
  memcache.delete(CACHE_KEY)


@once
def everything():
  """Every championship that is saved, the oldest first, and the rehearsal, from memcache."""
  if _known.get():
    return _known.get()[1]
  title_dbs = memcache.get(CACHE_KEY)
  if title_dbs is None:
    title_dbs = sorted(model.ChessChampionship.query().fetch(), key=lambda db: db.year)
    memcache.set(CACHE_KEY, title_dbs, time=10 * 60)
  return title_dbs


def real(year):
  """The championship of a year, or None until there is something to save."""
  return next((db for db in everything() if db.year == year and not db.demo), None)


def demo():
  return next((db for db in everything() if db.demo), None)


def new(year, demo=False):
  """One with nothing in it. It isn't saved."""
  return model.ChessChampionship(id=DEMO if demo else str(year), year=year, demo=demo)


def of_year(year):
  """The championship of a year, saved or not."""
  return real(year) or new(year)


def current_year(today=None):
  """The one that is on, or was last: until the next tour closes nothing comes after it."""
  return chess_tour.closed_year(today or slam_store.today())


def championships(today=None):
  """The years that have one, the oldest first."""
  today = today or slam_store.today()
  return [year for year in chess_tour.years(today) if year <= current_year(today)]


###############################################################################
# The World Champion
###############################################################################
def history():
  """[(year, id of whoever had the title after it)] of the title matches that were played, the
  oldest first."""
  return [(db.year, db.winner_id) for db in everything() if db.winner_id and not db.demo]


def champion_of(title_db):
  """Who goes into the title match of a championship as the World Champion: an id, or None when
  the title is open.

  It is whoever the arbiter says, or whoever had it last: the title stays with them also in a
  year when nobody played for it. Before the first title match of all it is whoever was first
  in the Elo of the club the day that the first tour closed. Somebody who has left the club
  can't defend it."""
  can = by_id()
  before = [db for db in everything() if db.year < title_db.year and not db.demo]
  for said in [title_db.champion_id, *map(left_with, reversed(before))]:
    if said is not None:
      return said if said in can else None
  first = _leader(tuple(sorted(players())), chess_tour.window(chess_tour.FIRST)[1])
  return players()[first[0]].key.id() if first else None


def left_with(title_db):
  """Who had the title when a championship was over, or stopped halfway: an id, 0 for nobody,
  or None when it has nothing to say about it."""
  drawn = title_db.draw['champion'] if title_db.draw else None
  said = (title_db.winner_id, drawn, title_db.champion_id)
  return next((user_id for user_id in said if user_id is not None), None)


# user_db: the member. titles: how many title matches they have won, a defence too. years: of
# them. since: the first year of the ones in a row that they still hold. leads: the day that
# they took the lead of the Elo, for a champion without a title yet.
Champion = collections.namedtuple('Champion', 'user_db titles years since leads')


def reigning(today=None):
  """The World Champion as of today, or None while the title is open."""
  title_db = of_year(current_year(today))
  user_id = title_db.winner_id or (
    title_db.draw['champion'] if title_db.draw else champion_of(title_db)
  )
  user_db = by_id().get(user_id)
  return champion(user_db) if user_db else None


def champion(user_db):
  """Champion() of a member, whether they have the title now or not."""
  reign = chess_title.reigns(history()).get(user_db.key.id())
  if reign:
    return Champion(user_db, len(reign.years), reign.years, reign.since, None)
  first = _leader(tuple(sorted(players())), None)
  leads = first[1] if first and players()[first[0]].key == user_db.key else None
  return Champion(user_db, 0, [], None, leads)


# For the page of a player (chess_tour.of). place: in the tour, None for the World Champion or
# without a game. years: of their titles. url: of the tour.
Standing = collections.namedtuple('Standing', 'place points year champion titles years since url')


def standing_of(user_db):
  """How a member stands in the tour of the year, and what they have won. None for whoever isn't
  in the Chess club or has no chess.com name."""
  if not user_db or user_db.key.id() not in by_id():
    return None
  year = chess_tour.current(slam_store.today())
  row = next((row for row in standings(year) if row['member'].key == user_db.key), None)
  now, won = reigning(), champion(user_db)
  return Standing(
    place=row['place'] if row else None,
    points=row['points'] if row else 0,
    year=year,
    champion=bool(now and now.user_db.key == user_db.key),
    titles=won.titles,
    years=won.years,
    since=won.since,
    url=flask.url_for('chess_tour', year=year),
  )


###############################################################################
# Who may do what
###############################################################################
class Arbiter(branches.Branch, key='chess-tour'):
  """The arbiter has full control of the championship, and so has whoever runs the Chess club
  (its captain and the founders) and the admins."""

  name = 'Poures Chess Tour'
  icon = '/p/img/chess/wK.svg'
  title = 'Διαιτητής στο σκάκι'
  room = 'chess_arbiter'
  known = True
  nobody = 'Nobody. Whoever runs Chess runs it too.'
  can = (
    'Λες πότε γίνεται η κλήρωση για τον τίτλο, και την κάνεις από την αρχή αν χρειαστεί.',
    'Βάζεις και βγάζεις Candidates, και λες ποιος υπερασπίζεται τον τίτλο.',
    'Γράφεις όποιο αποτέλεσμα δεν ήρθε από το chess.com, και διορθώνεις όποιο δεν είναι σωστό.',
    'Όταν κάποιος δεν μπορεί να παίξει, λες ποιος περνάει ή ποιος μπαίνει στη θέση του.',
    'Βλέπεις ποιοι παρακολουθούν, και θυμίζεις σε δύο παίχτες τον αγώνα τους.',
  )
  cannot = (
    'Η κλήρωση βγαίνει στην τύχη, και δεν τη βλέπει κανείς πριν από τους άλλους.',
    'Οι πόντοι του Tour και τα Elo βγαίνουν από τις παρτίδες. Δεν τα γράφει κανείς.',
    'Τα μέλη του club τα έχει η πρώτη σκακιέρα.',
  )
  asks = (
    'Παίζεις κι εσύ; Για τον δικό σου αγώνα αποφασίζει άλλος.',
    'Τις αποφάσεις σου τις διαβάζουν όλοι. Αν άλλαξες γνώμη, πάτα Αναίρεση.',
    'Κάνε την κλήρωση μια ώρα που μπορούν να τη δουν όλοι.',
  )
  small = 'Το ρολόι ξεκινάει με την υπογραφή σου.'
  why = 'Ποιος παίρνει τον τίτλο.'
  under = clubs.CHESS
  steps = (
    branches.Step(
      'result',
      'Γράψε ένα αποτέλεσμα',
      'Για τον αγώνα που δεν ήρθε από το chess.com. Αν μετανιώσεις, το γυρίζεις πίσω.',
      tap=branches.Tap(
        'Κέρδισε',
        'Νικητής',
        (
          (branches.SPUD, 'Με τα λευκά. Έφαγε τη βασίλισσα, στ’ αλήθεια.'),
          (branches.CHIP, 'Με τα μαύρα. Σκέφτεται ακόμα.'),
        ),
      ),
    ),
  )

  def is_run_by(self, user_db):
    return super().is_run_by(user_db) or clubs.runs(user_db, clubs.CHESS)


def arbiter():
  """Whoever has the job and has signed for it, or None."""
  return branches.runner('chess-tour')


def runs(user_db):
  return branches.runs(user_db, 'chess-tour')


###############################################################################
# How it stands
###############################################################################
# Ids. next: who comes in when somebody can't, in the order of the tour.
Field = collections.namedtuple('Field', 'champion candidates next')


def field(title_db):
  """Who plays: as the standings and the arbiter say now, or as it was drawn."""
  if title_db.draw:
    return Field(title_db.draw['champion'], list(title_db.draw['entrants']), [])
  ranked, can, champion_id = order(title_db.year), by_id(), champion_of(title_db)
  added = [user_id for user_id in title_db.added if user_id in can]
  candidates = chess_title.candidates(
    ranked, champion_id, title_db.declined, added, chess_tour.PLACES
  )
  said = [champion_id, *candidates, *title_db.declined]
  return Field(champion_id, candidates, [user_id for user_id in ranked if user_id not in said])


def drawn_at(title_db):
  """When the last word of the draw is out, and the first matches open."""
  return title_db.draw_at + timedelta(seconds=chess_title.show_seconds(title_db.draw))


def phase(title_db, now=None):
  now = now or datetime.utcnow()
  if not title_db.draw:
    return FIELD
  if now < title_db.draw_at:
    return COUNTDOWN
  if now < drawn_at(title_db):
    return DRAW
  return OVER if title_db.winner_id else PLAYING


def revealed(title_db, now=None):
  """How many names of the draw are out."""
  seconds = ((now or datetime.utcnow()) - title_db.draw_at).total_seconds()
  return chess_title.revealed(title_db.draw, seconds)


def rounds(title_db):
  """Every match as it stands (chess_title.play). Only once the draw is out."""
  return chess_title.play(title_db.draw, title_db.games or [], title_db.rulings)


def title_pair(title_db):
  """(who has the title, who plays them for it, the title match): ids, and None for whatever
  isn't known yet. While the draw is on nobody hears a name of it from here."""
  is_out = title_db.draw and phase(title_db) in (PLAYING, OVER)
  match = chess_title.title_match(rounds(title_db)) if is_out else None
  if match and match.is_known:
    return (*match.players, match)
  return field(title_db).champion, None, None


def seconds(value):
  return int(value.replace(tzinfo=UTC).timestamp())


###############################################################################
# Changes
###############################################################################
def snapshot(title_db):
  """What it is now, for the way back."""
  found = {}
  for name in KEPT:
    value = getattr(title_db, name)
    if isinstance(value, datetime):
      value = value.isoformat()
    # ndb keeps on working in the lists that it gives.
    found[name] = list(value) if isinstance(value, list) else value
  return found


def put_back(title_db, before):
  for name in KEPT:
    value = before.get(name)
    if name in ('draw_at', 'finished') and value:
      value = datetime.fromisoformat(value)
    setattr(title_db, name, value or [] if name in ('declined', 'added') else value)


def settle(title_db, now):
  """Brings what follows from the results in step: which matches have opened and who has the
  title. Returns what is new in it, as (kind, key of a match) for chess_notify.py."""
  news, opened = [], dict(title_db.opened or {})
  had = title_db.winner_id
  title_db.winner_id = None
  if title_db.draw:
    found = rounds(title_db)
    for match in chess_title.matches(found):
      mark = opened.get(match.key)
      if not match.is_known:
        opened.pop(match.key, None)
      elif not mark or sorted(mark['players']) != sorted(match.players):
        at = max(now, drawn_at(title_db))
        opened[match.key] = {'at': seconds(at), 'players': match.players}
        if match.state == chess_title.OPEN:
          news.append(('open', match.key))
    title_db.winner_id = chess_title.champion_of(found)
  title_db.opened = opened
  if title_db.winner_id != had:
    title_db.finished = now if title_db.winner_id else None
    if title_db.winner_id:
      news.append(('champion', chess_title.TITLE))
  return news


def change(title_db, fn, by=None, now=None, step=None):
  """Runs fn(title_db) on a championship as it is in the datastore now and saves it. fn
  returns what to write in the decisions, True to write nothing there, or None when there is
  nothing to change. by: the member who did it, for a change that can be taken back; the site
  has none. step: the one the page had, for what must not happen twice.

  Returns the championship as it was saved, or None."""
  now = now or datetime.utcnow()
  key, year, is_demo = title_db.key, title_db.year, title_db.demo

  def txn():
    fresh = key.get(use_cache=False, use_memcache=False) or new(year, is_demo)
    if step is not None and step != fresh.step:
      return None, []
    before = snapshot(fresh)
    done = fn(fresh)
    if not done:
      return None, []
    if by:
      fresh.past = ([*(fresh.past or []), before])[-MOST_BACK:]
      fresh.step += 1
      if done is not True:
        fresh.log = [*(fresh.log or []), dict(done, at=seconds(now), by=by.key.id())]
    news = settle(fresh, now)
    fresh.put()
    return fresh, news

  with known():
    saved, news = ndb.transaction(txn)
  if saved:
    forget()
    tell(saved, news, by, now)
  return saved


def tell(title_db, news, by, now):
  """The notifications of what is new. A match that opens with the end of the draw waits for
  it, and what somebody wrote down by hand waits for them to change their mind."""
  import chess_notify

  found = rounds(title_db) if title_db.draw else []
  for kind, key in news:
    left = title_db.opened[key]['at'] - seconds(now)
    wait = left if left > 0 else chess_notify.QUIET if by else 0
    chess_notify.queue(
      title_db,
      kind,
      wait,
      key=key,
      players=chess_title.find(found, key).players,
      winner=title_db.winner_id,
      drawn=seconds(title_db.draw_at),
    )


def last_change(title_db):
  """What undo() would take back: its line in the decisions, {} for a change that has none,
  or None when there is nothing left to take back."""
  if not title_db.past:
    return None
  log = title_db.log or []
  return log[-1] if len(log) > len(title_db.past[-1].get('log') or []) else {}


def undo(title_db, by, step, now=None):
  """The last change of the arbiter never happened. The games that were found since then are
  found again."""
  now = now or datetime.utcnow()

  def txn():
    fresh = title_db.key.get(use_cache=False, use_memcache=False)
    if not fresh or not fresh.past or fresh.step != step:
      return None
    past = list(fresh.past)
    put_back(fresh, past.pop())
    fresh.past = past
    fresh.step += 1
    settle(fresh, now)
    fresh.put()
    return fresh

  saved = ndb.transaction(txn)
  if saved:
    forget()
    memcache.delete(LIVE_KEY % saved.ref)
    look_soon(saved, now)
  return saved


def delete(title_db):
  """The whole championship, or the rehearsal. The standings still say who plays."""
  title_db.key.delete()
  memcache.delete(LIVE_KEY % title_db.ref)
  forget()


###############################################################################
# Who plays
###############################################################################
def put_in(title_db, user_id, by, now=None):
  """Into the candidates, whatever their place in the tour, or back in after a no."""

  def fn(fresh):
    if fresh.draw or user_id not in by_id() or user_id in field(fresh).candidates:
      return None
    fresh.declined = [other for other in fresh.declined if other != user_id]
    if user_id not in field(fresh).candidates:
      if len(field(fresh).candidates) >= chess_title.MOST or user_id == field(fresh).champion:
        return None
      fresh.added = [*fresh.added, user_id]
    return dict(what='in', player=user_id)

  return change(title_db, fn, by, now)


def said_no(title_db):
  """Whoever said themselves that they can't, and can take it back (come_back). The others who
  are out were taken out by the arbiter, and only the arbiter puts them back in."""
  if title_db.demo:
    return []
  last = {row['player']: row['what'] for row in title_db.log or [] if row['what'] in ('in', 'out')}
  return [user_id for user_id in title_db.declined if last.get(user_id) != 'out']


def take_out(title_db, user_id, by=None, now=None):
  """Out of the candidates: the next one of the tour comes in. Without `by` it is their own no,
  which they can take back themselves (come_back)."""

  def fn(fresh):
    if fresh.draw or user_id not in field(fresh).candidates:
      return None
    was_added = user_id in fresh.added
    fresh.added = [other for other in fresh.added if other != user_id]
    if not was_added or user_id in field(fresh).candidates:
      fresh.declined = [*fresh.declined, user_id]
    return dict(what='out', player=user_id)

  return change(title_db, fn, by, now)


def come_back(title_db, user_id, now=None):
  """A candidate who said no can after all."""

  def fn(fresh):
    if fresh.draw or user_id not in said_no(fresh):
      return None
    fresh.declined = [other for other in fresh.declined if other != user_id]
    return True

  return change(title_db, fn, None, now)


def set_champion(title_db, user_id, by, now=None):
  """Who has the title to lose. 0: nobody, whoever wins the draw has it."""

  def fn(fresh):
    if fresh.draw or (user_id and user_id not in by_id()):
      return None
    if (field(fresh).champion or 0) == user_id:
      return None
    fresh.champion_id = user_id
    fresh.added = [other for other in fresh.added if other != user_id]
    return dict(what='champion', player=user_id)

  return change(title_db, fn, by, now)


###############################################################################
# The draw
###############################################################################
def make_draw(title_db, wait, by, now=None, rng=None):
  """Draws all of it now, and its names come out after `wait` seconds. Nobody can see one
  before its time: it is in the datastore, and never in a page."""
  now = now or datetime.utcnow()

  def fn(fresh):
    who = field(fresh)
    if fresh.draw or not chess_title.can_draw(who.candidates, who.champion):
      return None
    fresh.draw = chess_title.draw(who.candidates, who.champion, rng)
    fresh.draw_at = now + timedelta(seconds=wait)
    fresh.opened, fresh.games, fresh.rulings, fresh.ignored = {}, [], {}, []
    return dict(what='draw')

  saved = change(title_db, fn, by, now)
  if saved:
    import chess_notify

    memcache.delete(LIVE_KEY % saved.ref)
    chess_notify.draw_is_coming(saved, wait, by)
  return saved


def cancel_draw(title_db, by, now=None):
  """Back to who plays, for a new draw. The games that were played for this one don't count."""

  def fn(fresh):
    if not fresh.draw:
      return None
    fresh.draw, fresh.draw_at = None, None
    fresh.opened, fresh.games, fresh.rulings, fresh.ignored = {}, [], {}, []
    return dict(what='cancel')

  return change(title_db, fn, by, now)


def replace(title_db, out, new_id, by, now=None):
  """Somebody else in the place of a candidate who hasn't played yet."""

  def fn(fresh):
    if not fresh.draw or new_id not in by_id() or out not in fresh.draw['entrants']:
      return None
    if new_id in [fresh.draw['champion'], *fresh.draw['entrants']]:
      return None
    if chess_title.has_played(rounds(fresh), out):
      return None
    fresh.draw = chess_title.swap(fresh.draw, out, new_id)
    return dict(what='swap', player=new_id, out=out)

  return change(title_db, fn, by, now)


###############################################################################
# Results
###############################################################################
def set_result(title_db, key, number, result, by, now=None):
  """The arbiter writes a result down, puts another one in its place, or takes the game out
  (None): then it doesn't count, also when chess.com still has it."""
  now = now or datetime.utcnow()

  def fn(fresh):
    if phase(fresh, now) not in (PLAYING, OVER):
      return None
    match = chess_title.find(rounds(fresh), key)
    if not match or not match.is_known or not 0 < number <= match.count:
      return None
    slot = match.slots()[number - 1]
    game, games = slot['game'], list(fresh.games or [])
    said = dict(what='result', match=match.label, number=number, result=result)
    if game:
      if game['result'] == result:
        return None
      at = games.index(game)
      if result:
        games[at] = dict(game, result=result, by=by.key.id())
      else:
        games.pop(at)
        if game.get('url'):
          fresh.ignored = [*(fresh.ignored or []), game['url']]
    elif not result or match.state == chess_title.OVER:
      return None
    else:
      white, black = match.players[slot['white']], match.players[1 - slot['white']]
      games.append(
        dict(
          match=key,
          white=white,
          black=black,
          result=result,
          ended=seconds(now),
          by=by.key.id(),
        )
      )
    fresh.games = games
    return dict(said, white=match.players[slot['white']])

  return change(title_db, fn, by, now)


def rule(title_db, key, winner_id, by, now=None):
  """Somebody goes through without playing for it, or with the match not over. None: the games
  decide again."""
  now = now or datetime.utcnow()

  def fn(fresh):
    if phase(fresh, now) not in (PLAYING, OVER):
      return None
    match, rulings = chess_title.find(rounds(fresh), key), dict(fresh.rulings or {})
    if not match or not match.is_known:
      return None
    if winner_id is None:
      if not rulings.pop(key, None):
        return None
    elif winner_id not in match.players or rulings.get(key, {}).get('winner') == winner_id:
      return None
    else:
      rulings[key] = dict(winner=winner_id, at=seconds(now), by=by.key.id())
    fresh.rulings = rulings
    return dict(what='rule', match=match.label, player=winner_id)

  return change(title_db, fn, by, now)


###############################################################################
# The games on chess.com
###############################################################################
def live(title_db):
  """{match: the games being played}, as chess.com said last, or None when it hasn't yet."""
  return memcache.get(LIVE_KEY % title_db.ref)


def look(title_db, now=None):
  """Asks chess.com about every match that is open: the games that are over go in, and the
  ones being played are kept for the page. Returns how many were new."""
  now = now or datetime.utcnow()
  if title_db.demo or phase(title_db, now) != PLAYING:
    return 0
  can, playing, over = by_id(), dict(live(title_db) or {}), {}
  known = [game.get('url') for game in title_db.games or []] + (title_db.ignored or [])
  for match in chess_title.matches(rounds(title_db)):
    names = {
      can[user_id].chess.strip().lower(): user_id for user_id in match.players if user_id in can
    }
    if match.state != chess_title.OPEN or len(names) < 2:
      playing.pop(match.key, None)
      continue
    opened = title_db.opened[match.key]['at']
    found = chess_games.between(*names, since=opened, now=seconds(now))
    if found is None:
      continue
    found = [dict(game, white=names[game['white']], black=names[game['black']]) for game in found]
    over[match.key], playing[match.key] = chess_title.belongs(match, found, opened, known)
  memcache.set(LIVE_KEY % title_db.ref, playing, time=LIVE_SECONDS)
  count = sum(len(games) for games in over.values())
  if not count:
    return 0

  def fn(fresh):
    if not fresh.draw or fresh.draw_at != title_db.draw_at:
      return None
    games = list(fresh.games or [])
    known = [game.get('url') for game in games] + (fresh.ignored or [])
    for key, found in over.items():
      games += [dict(game, match=key) for game in found if game['url'] not in known]
    if len(games) == len(fresh.games or []):
      return None
    fresh.games = sorted(games, key=lambda game: game.get('ended') or 0)
    return True

  return count if change(title_db, fn, None, now) else 0


def look_soon(title_db, now=None):
  """For every page that watches: chess.com is asked behind its back, once a minute."""
  if title_db.demo or phase(title_db, now) != PLAYING:
    return False
  if not memcache.add(LOOK_KEY % title_db.ref, 1, time=LOOK_SECONDS):
    return False
  deferred.defer(look_later, title_db.year)
  return True


def look_later(year):
  title_db = real(year)
  if title_db:
    look(title_db)


def hourly(now=None):
  """Cron: the matches nobody is watching, and the end of a tour. (new games, told)."""
  import chess_notify

  now = now or datetime.utcnow()
  count = sum(look(title_db, now) for title_db in everything() if not title_db.demo)
  return count, chess_notify.tour_is_over(slam_store.local_date(now))


###############################################################################
# The rehearsal
###############################################################################
def rehearse(by, today=None):
  """A new one, with the ones who would play now. There is only one at a time."""
  year = current_year(today)
  who = field(of_year(year))
  title_db = new(year, demo=True)
  title_db.champion_id = who.champion or 0
  title_db.added = who.candidates
  title_db.declined = [user_id for user_id in order(year) if user_id not in who.candidates]
  title_db.put()
  memcache.delete(LIVE_KEY % DEMO)
  forget()
  return title_db


def play_next(title_db, by, now=None, rng=None):
  """The next game of the rehearsal ends, as it would probably end."""
  now, rng = now or datetime.utcnow(), rng or random.SystemRandom()
  if not title_db.demo or phase(title_db, now) != PLAYING:
    return None
  match = next(
    match for match in chess_title.matches(rounds(title_db)) if match.state == chess_title.OPEN
  )
  game = chess_title.pretend(match, elos(), rng)

  def fn(fresh):
    fresh.games = [*(fresh.games or []), dict(game, match=match.key, ended=seconds(now))]
    return True

  return change(title_db, fn, by, now)
