"""What the World Championship of chess tells people, and when: on their phone only (push.py),
in deferred tasks and in the language of each. A rehearsal tells nobody anything.

What the arbiter writes down by hand goes out ten minutes later, if it is still true: what was
sent by a slip was never sent. What the site finds on chess.com by itself goes out at once."""

from datetime import timedelta

import flask
from google.appengine.ext import deferred

import branches
import chess_club
import chess_store
import chess_title
import chess_tour
import club_notify
import clubs
import i18n
import model
import push

QUIET = int(club_notify.QUIET.total_seconds())
SLIP = 30  # seconds to take a draw back before anybody hears of it
LATE = timedelta(days=14)  # after so long nobody has to hear that a tour has ended
AGAIN = 12 * 60 * 60  # seconds between two nudges for the same match


def queue(title_db, kind, wait=0, **data):
  """Sends a kind of message to everybody that it is for, after `wait` seconds."""
  if not title_db.demo:
    deferred.defer(send_all, title_db.year, kind, data, _countdown=wait)


def members():
  """Everybody in the Chess club, also whoever has no chess.com name: they can watch."""
  return [db for db in model.User.query(model.User.clubs == clubs.CHESS) if db.active]


def send_all(year, kind, data):
  club_notify.ensure_config()
  title_db = chess_store.real(year)
  if not title_db or not is_true(title_db, kind, data):
    return
  for user_id in audience(title_db, kind, data):
    deferred.defer(send_one, year, kind, user_id, data)


def is_true(title_db, kind, data):
  """Whether what it says still holds, when it is time to say it."""
  if kind == 'field':
    return not title_db.draw
  if not title_db.draw or data.get('drawn') not in (None, chess_store.seconds(title_db.draw_at)):
    return False
  if kind == 'draw':
    return True
  match = chess_title.find(chess_store.rounds(title_db), data['key'])
  if kind == 'champion':
    return title_db.winner_id == data['winner']
  return match.state == chess_title.OPEN and match.players == data['players']


def audience(title_db, kind, data):
  """The ids of whoever hears it."""
  field = chess_store.field(title_db)
  if kind == 'field':
    arbiter_db = branches.runner('chess-tour')
    ids = [*field.candidates, field.champion, arbiter_db.key.id() if arbiter_db else None]
  elif kind == 'nudge' or (kind == 'open' and data['key'] != chess_title.TITLE):
    ids = data['players']
  else:
    ids = [user_db.key.id() for user_db in members()]
  return [user_id for user_id in dict.fromkeys(ids) if user_id and user_id != data.get('by')]


def send_one(year, kind, user_id, data):
  club_notify.ensure_config()
  title_db, user_db = chess_store.real(year), model.User.get_by_id(user_id)
  if not title_db or not user_db or not user_db.active or not is_true(title_db, kind, data):
    return
  with push.in_lang(user_db):
    title, body, url = WORDS[kind](title_db, user_db, data)
  ttl = push.ttl_until(chess_store.drawn_at(title_db)) if kind == 'draw' else push.TTL
  push.send(user_db, title, body, url, tag='chess-title-%d-%s' % (year, kind), ttl=ttl)


###############################################################################
# When
###############################################################################
def draw_is_coming(title_db, wait, by):
  """The whole Chess club can be there for it."""
  minutes = wait // 60
  queue(
    title_db,
    'draw',
    SLIP if minutes else 0,
    minutes=minutes,
    drawn=chess_store.seconds(title_db.draw_at),
    by=by.key.id(),
  )


def tour_is_over(today):
  """Cron: once the last games of a tour are in, the candidates hear that they are in it, the
  champion that somebody is coming, and the arbiter that the draw is next. Once a year.
  Returns whether they were told now."""
  year = chess_tour.closed_year(today)
  if not chess_tour.is_final(year, chess_club.updated()):
    return False
  if today > chess_tour.window(year)[1] + LATE:
    return False
  return call(chess_store.of_year(year))


def call(title_db):
  """The same whenever the arbiter wants it."""

  def fn(fresh):
    if fresh.draw or (fresh.told or {}).get('field'):
      return None
    fresh.told = dict(fresh.told or {}, field=True)
    return True

  saved = chess_store.change(title_db, fn)
  if saved:
    queue(saved, 'field')
  return bool(saved)


def nudge(title_db, key, by, now):
  """Whoever runs it reminds two players of their match. False when somebody just has."""

  def fn(fresh):
    match = chess_title.find(chess_store.rounds(fresh), key) if fresh.draw else None
    if not match or match.state != chess_title.OPEN:
      return None
    told = dict(fresh.told or {})
    if chess_store.seconds(now) - (told.get('nudge-' + key) or 0) < AGAIN:
      return None
    fresh.told = dict(told, **{'nudge-' + key: chess_store.seconds(now)})
    return True

  saved = chess_store.change(title_db, fn, None, now)
  if saved:
    players = chess_title.find(chess_store.rounds(saved), key).players
    queue(saved, 'nudge', key=key, players=players, by=by.key.id())
  return bool(saved)


###############################################################################
# The words
###############################################################################
def nick(user_id):
  user_db = model.User.get_by_id(user_id)
  return user_db.nickname if user_db else i18n.gettext('Πρώην μέλος')


def page(title_db):
  return flask.url_for('chess_championship', year=title_db.year)


def of_field(title_db, user_db, data):
  _ = i18n.gettext
  year, field = title_db.year, chess_store.field(title_db)
  if user_db.key.id() in field.candidates:
    return (
      _('Είσαι στους Candidates'),
      _(
        'Το Poures Chess Tour {year} έκλεισε. Όποιος κερδίσει τους Candidates παίζει για τον τίτλο. Δεν μπορείς; Πες το με ένα tap.',
        year=year,
      ),
      page(title_db),
    )
  if user_db.key.id() == field.champion:
    return (
      _('Έρχονται για τον τίτλο σου'),
      _(
        'Το Poures Chess Tour {year} έκλεισε. Οι Candidates παίζουν μεταξύ τους, και όποιος μείνει έρχεται να σου πάρει τον τίτλο.',
        year=year,
      ),
      page(title_db),
    )
  return (
    _('Η κλήρωση είναι δική σου'),
    _('Το Poures Chess Tour {year} έκλεισε. Δες ποιοι παίζουν και κλήρωσε.', year=year),
    flask.url_for('chess_arbiter'),
  )


def of_draw(title_db, user_db, data):
  _ = i18n.gettext
  minutes = data['minutes']
  title = _('Κλήρωση σε {n} λεπτά', n=minutes) if minutes else _('Η κλήρωση ξεκινάει τώρα')
  body = _(
    'World Championship {year}: τα ονόματα βγαίνουν ένα ένα, για όλους την ίδια στιγμή.',
    year=title_db.year,
  )
  return title, body, page(title_db)


def of_open(title_db, user_db, data):
  _ = i18n.gettext
  match = chess_title.find(chess_store.rounds(title_db), data['key'])
  names, user_id = [nick(player) for player in match.players], user_db.key.id()
  if user_id not in match.players:
    title = 'Title match: %s – %s' % tuple(names)
    body = _(
      'Παίζουν για τον τίτλο του παγκόσμιου πρωταθλητή του {year}, σε {n} παρτίδες.',
      year=title_db.year,
      n=match.count,
    )
    return title, body, page(title_db)
  mine = match.players.index(user_id)
  other = names[1 - mine]
  if not match.is_title:
    title = _('Παίζεις με: {name}', name=other)
  elif user_id == title_db.draw['champion']:
    title = _('Έρχεται για τον τίτλο σου: {name}', name=other)
  else:
    title = _('Παίζεις για τον τίτλο με: {name}', name=other)
  text = (
    '{stage}: {n} παρτίδες στο chess.com. Στην πρώτη έχεις τα λευκά.'
    if match.first == mine
    else '{stage}: {n} παρτίδες στο chess.com. Στην πρώτη έχεις τα μαύρα.'
  )
  return title, _(text, stage=match.stage, n=match.count), page(title_db)


def of_nudge(title_db, user_db, data):
  _ = i18n.gettext
  match = chess_title.find(chess_store.rounds(title_db), data['key'])
  others = [player for player in match.players if player != user_db.key.id()]
  return (
    _('Σε περιμένει ο αγώνας με: {name}', name=nick(others[0])),
    _(
      '{stage}: {done} από {n} παρτίδες ως τώρα. Παίξτε daily ή rapid, όπως σας βολεύει.',
      stage=match.stage,
      done=len(match.games),
      n=match.count,
    ),
    page(title_db),
  )


def of_champion(title_db, user_db, data):
  _ = i18n.gettext
  winner_id = title_db.winner_id
  winner_db = model.User.get_by_id(winner_id)
  titles = chess_store.champion(winner_db).titles if winner_db else 1
  if user_db.key.id() == winner_id:
    title = _('Είσαι παγκόσμιος πρωταθλητής!')
  else:
    title = _('Παγκόσμιος πρωταθλητής {year}: {name}', year=title_db.year, name=nick(winner_id))
  if titles < 2:
    body = _('Για πρώτη φορά. Για να γίνεις πρωταθλητής, πρέπει να κερδίσεις τον πρωταθλητή.')
  else:
    body = _('{n} φορές παγκόσμιος πρωταθλητής', n=titles)
  return title, body, page(title_db)


WORDS = {
  'field': of_field,
  'draw': of_draw,
  'open': of_open,
  'nudge': of_nudge,
  'champion': of_champion,
}
