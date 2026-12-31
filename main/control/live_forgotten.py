"""Admin > Forgotten matches: the live matches that closed, ended or were cancelled by themselves
because everybody forgot about them (live_store.py), for the admins to follow up (Lipis,
2026-12-30: "the games that are auto canceled or auto finished, give me in the admin like a
nice control to see what happened to follow up").

What happened to each comes from live_tape.py. What to do about it is here: ask the two, put
the result right or write it down, put the match on again or end it, delete it, or say that it's
fine. Nobody has to say anything about one that somebody has won, or that went on.

The live matches that somebody has deleted are under them, for as long as they can come back
(live_store.delete()). English only, as all of the admin."""

from datetime import datetime
from urllib.parse import quote

from google.appengine.ext import ndb
import flask

import auth
import former
import i18n
from i18n import gettext as _
import live_score
import live_store
import live_tape
import match_cache
import model
import slam_store
import util

from main import app
from . import live
from .poker import day_time

STATES = {
  'on': ('On again', 'ok'),
  'closed': ('On hold', 'warn'),
  'over': ('Ended by itself', 'warn'),
  'cancelled': ('Cancelled', 'warn'),
}


def waiting():
  """Those that somebody has to follow up, for the Admin home, the newest first. A demo isn't
  one of them."""
  live_dbs = [live_db for live_db in live_store.unsettled() if not live_db.demo]
  live_dbs.sort(key=lambda live_db: live_db.created, reverse=True)
  return [
    {
      'id': live_db.key.id(),
      'players': former.members(live_db.player_keys),
      'names': names_of(live_db),
      'state': STATES[live_db.status][0],
      'score': text_of(live_store.score_of(live_db)),
    }
    for live_db in live_dbs
  ]


def text_of(score):
  """The score in words, nothing when nobody ever wrote one."""
  return score.text() if score.started else ''


def names_of(live_db):
  with i18n.speaking('en'):
    return ' – '.join(live.player_names(live_db))


@app.route('/admin/forgotten/')
@auth.admin_required
def admin_forgotten():
  now = datetime.utcnow()
  live_dbs = live_store.by_themselves(now)
  ndb.get_multi([db.match_key for db in live_dbs if db.match_key])  # all at once, to the cache
  with i18n.speaking('en'):
    shown = [look(live_db, now) for live_db in live_dbs]
    deleted = [gone(deleted_db, now) for deleted_db in live_store.deleted(now)]
  return flask.render_template(
    'admin/admin_forgotten.html',
    html_class='admin-forgotten',
    title='Forgotten matches',
    back_url_for='admin',
    groups=[
      [one for one in shown if one['db'].unsettled],
      [one for one in shown if not one['db'].unsettled],
    ],
    deleted=deleted,
    kept=live_store.KEPT.days,
    form=live.LiveForm(),
  )


@app.route('/admin/forgotten/<int:live_id>/', methods=['POST'])
@auth.admin_required
def admin_forgotten_do(live_id):
  """One tap on one of them: `do` is on, over, settle, delete, or the Undo of those two."""
  if not live.LiveForm().validate_on_submit():
    flask.abort(400)
  me, what = auth.current_user_db(), flask.request.values.get('do')
  back = flask.redirect(flask.url_for('admin_forgotten'))
  if what == 'restore':
    deleted_db = model.DeletedLive.get_by_id(live_id)
    if deleted_db and live_store.restore(deleted_db):
      flask.flash('%s is back.' % names_of(deleted_db.live), category='success')
    return back
  live_db = model.LiveMatch.get_by_id(live_id)
  if not live_db:
    flask.flash('That match is gone.', category='warning')
    return back
  by, names = live_store.by_of(me), names_of(live_db)
  if what == 'on':
    live.act(live_db, me, 'still', '', {})
    return flask.redirect(live.live_url(live_db))
  if what == 'over':
    said = end(live_db, by)
    if said:
      flask.flash('%s is over. %s' % (names, said), category='success')
  elif what == 'settle':
    if live_store.settle(live_db.key, by):
      undo_url = flask.url_for('admin_forgotten_do', live_id=live_id, do='unsettle')
      util.flash_undo('%s: all good.' % names, 'Undo', undo_url)
  elif what == 'unsettle':
    live_store.unsettle(live_db.key)
  elif what == 'delete' and live_db.demo:
    live_store.erase(live_db)
    flask.flash('The virtual match is deleted.', category='success')
  elif what == 'delete':
    deleted_db = live_store.delete(live_db, me)
    said = '%s is deleted.'
    if deleted_db and deleted_db.stays:
      said = '%s is deleted. The result is what it was before.'
    elif deleted_db and deleted_db.match:
      said = '%s is deleted, with its result.'
    undo_url = flask.url_for('admin_forgotten_do', live_id=live_id, do='restore')
    util.flash_undo(said % names, 'Undo', undo_url)
  else:
    flask.abort(400)
  return back


def end(live_db, by):
  """An admin ends one that is on hold. Returns what has become of it, in words, or None if
  somebody has ended it a moment ago."""
  if live_store.is_empty(live_db, live_store.score_of(live_db)):
    is_done = live_store.cancel(live_db, by)
    return 'They never started, so nothing is saved.' if is_done else None
  match_db, _slam, error = live_store.finish(live_db, by)
  if error:
    return None
  if live_db.demo:
    return 'A virtual match is never saved.'
  if not match_db:
    return 'No set was finished, so nothing is saved.'
  return 'It is saved as %s.' % sets_text(live_store.sets_in(live_db, match_db))


def sets_text(sets):
  return '%d–%d' % tuple(sets) if sets else '?'


###############################################################################
# What the page says of each
###############################################################################
def look(live_db, now):
  """Everything there is to know about one of them."""
  actions = live_store.so_far(live_db, now)
  score = live_score.replay(actions)
  dbs = former.members(live_db.player_keys)
  names = [db.nickname for db in dbs]
  opener = 'u%d' % live_db.user_key.id()
  events = live_tape.events(live_db.created, opener, actions, live_db.log)
  name_of = names_for(live_db, events)
  result_db = result_of(live_db)

  def saved(match_db):
    return match_db.key.id(), sets_text(live_store.sets_in(live_db, match_db))

  return {
    'db': live_db,
    'players': dbs,
    'names': names,
    'score': text_of(score),
    'when': day_time(live_db.created, now),
    'state': state_of(live_db),
    'lines': lines([*events, *still_to_come(live_db, score)], live_db, names, name_of, now),
    'tape': live_tape.tape(live_db.created, actions, live_db.log, now),
    'result': saved(result_db) if result_db else None,
    'others': [saved(match_db) for match_db in others_of(live_db, result_db)],
    'asks': asks(live_db, dbs, score),
  }


def gone(deleted_db, now):
  """And of one that somebody has deleted."""
  live_db = deleted_db.live
  dbs = former.members(live_db.player_keys)
  return {
    'db': live_db,
    'players': dbs,
    'names': [db.nickname for db in dbs],
    'score': text_of(live_store.score_of(live_db)),
    'when': day_time(live_db.created, now),
    'by': former.member(deleted_db.user_key).nickname if deleted_db.user_key else 'the umpire',
    'stays': deleted_db.stays,
    'left': live_store.days_left(deleted_db, now),
  }


def state_of(live_db):
  """What it is by now, and the colour of its pill."""
  label, colour = STATES[live_db.status]
  if live_db.unsettled or live_db.status == 'on':
    return label, colour
  is_alone = [one['by'] for one in live_db.log if one['what'] in live_tape.ENDS][-1:] == [None]
  return ('Ended' if live_db.status == 'over' and not is_alone else label), ''


def names_for(live_db, events):
  """Who `by` is, in words, for whoever has done anything here."""
  bys = {event['by'] for event in events}
  ids = {live_store.by_key(by) for by in bys} | {
    ndb.Key(model.User, user_id) for event in events for user_id in event.get('rang') or []
  }
  keys = [key for key in ids if key]
  people = {key: db.nickname for key, db in zip(keys, former.members(keys))}
  umpire = live.umpire_name(live_db) if live_db.has_umpire else 'the umpire'

  def name_of(by):
    key = ndb.Key(model.User, by) if isinstance(by, int) else live_store.by_key(by)
    return people[key] if key else umpire

  return name_of


def result_of(live_db):
  """The match that it became, or that somebody wrote down for it, if it's still there."""
  ids = [one['match'] for one in live_db.log if one.get('match')]
  key = live_db.match_key or (ndb.Key(model.Match, ids[-1]) if ids else None)
  return key.get() if key else None


def others_of(live_db, result_db):
  """What else the two have on the ranking for that day, while nobody has said how this one
  went: it may be the same match twice."""
  if live_db.demo or not live_db.unsettled:
    return []
  day = slam_store.local_date(live_db.created)
  return [
    match_db
    for match_db in match_cache.player_matches(live_db.player1_key)
    if match_db.date == day
    and live_store.sets_in(live_db, match_db)
    and not (result_db and match_db.key == result_db.key)
  ]


def still_to_come(live_db, score):
  """What it does by itself if nobody does anything about it."""
  if live_db.status != 'closed':
    return []
  at = live_store.last_touch(live_db, score) + live_store.STILL
  is_empty = live_store.is_empty(live_db, score)
  what = 'cancelled' if is_empty or live_db.demo else 'over'
  return [{'what': what, 'at': at, 'by': None, 'score': '', 'sets': score.sets_won, 'next': True}]


def lines(events, live_db, names, name_of, now):
  """The events of live_tape.py as the page writes them: [{'day', 'time', 'text', 'note',
  'score': if it has changed, 'alone': it happened by itself, 'next': it hasn't happened yet}]."""
  found, before = [], '0–0'
  for event in events:
    day, time = day_time(event['at'], now).rsplit(', ', 1)
    text, note = words(event, live_db, names, name_of)
    score = event['score'].removesuffix(' 0–0') or before
    found.append(
      {
        'day': day,
        'time': time,
        'text': text,
        'note': note,
        'score': '' if score == before else score,
        'alone': event['by'] is None,
        'next': bool(event.get('next')),
      }
    )
    before = score
  return found


def words(event, live_db, names, name_of):
  """(what happened, and what goes with it)."""
  what, is_alone = event['what'], event['by'] is None
  who = '' if is_alone else name_of(event['by'])
  saved = ''
  if what == 'over':
    sets = event.get('sets') or [0, 0]
    saved = 'Saved as %s.' % sets_text(sets) if any(sets) else 'No set was finished: nothing saved.'
    if live_db.demo:
      saved = 'A virtual match is never saved.'
  if event.get('next'):
    if what == 'cancelled':
      return 'Cancelled, if nobody taps by then', ''
    return 'Ends by itself, if nobody taps by then', saved
  if what == live_tape.OPENED:
    sets = event.get('sets')
    return 'Opened by %s' % who, 'They were at %s in sets.' % sets_text(sets) if sets else ''
  if what == live_tape.STARTED:
    return 'First tap, by %s' % who, ''
  if what == live_tape.LAST:
    return 'Last tap, by %s' % who, ''
  if what == live_tape.SET:
    return '%s wins the set' % names[event['side']], ''
  if what == live_tape.WON:
    return 'Game, set and match %s' % names[event['side']], ''
  if what == 'closed':
    wait = '2 minutes' if live_db.demo else 'Half an hour'
    return 'Closed by itself', '%s without a tap. %s' % (wait, rang(event, live_db, name_of))
  if what == 'on':
    return 'On again, by %s' % who, ''
  if what == 'over':
    return 'Ended by itself' if is_alone else 'Ended by %s' % who, saved
  if what == 'cancelled':
    is_empty = event['score'] == '0–0'
    note = 'They never started.' if is_empty else 'Nothing of it is saved any more.'
    return 'Cancelled by itself' if is_alone else 'Cancelled by %s' % who, note
  if what == 'fixed' and event.get('match'):
    return 'Result written down by %s' % who, ''
  if what == 'fixed':
    return 'Score put right by %s' % who, ''
  if what == 'deleted':
    return 'Saved result deleted by %s' % who, ''
  return 'All good, says %s' % who, ''


def rang(event, live_db, name_of):
  """Who knows that it closed."""
  if live_db.demo:
    return 'A virtual match asks nobody.'
  if 'rang' not in event:
    return 'They had not started, so no phone rang.'
  heard = [name_of(user_id) for user_id in event['rang']]
  return 'Asked on their phone: %s.' % ', '.join(heard) if heard else 'Nobody has notifications on.'


def asks(live_db, dbs, score):
  """[(name, the chat on WhatsApp with the question in it, '' without a number)] of the two."""
  me = auth.current_user_db()
  if live_db.demo or live_db.status == 'on':
    return []
  names = ' – '.join(db.nickname for db in dbs)
  found = []
  for db in dbs:
    if isinstance(db, former.FormerMember) or db.key == me.key:
      continue
    chat = db.whatsapp_url() if me.sees_phone_of(db) else ''
    with i18n.speaking(db.lang):
      text = question(live_db, names, score)
    found.append((db.nickname, '%s?text=%s' % (chat, quote(text)) if chat else ''))
  return found


def question(live_db, names, score):
  """What an admin asks each of them, in their own language."""
  if live_db.status == 'cancelled':
    return _('{names}: παίξατε τελικά; Στο live δεν γράφτηκε σκορ.', names=names)
  if live_db.status == 'over':
    return _('{names}: {score}. Πώς τελείωσε;', names=names, score=score.text())
  url = util.site_root() + flask.url_for('live_chair', ref=live_db.ref)
  return _('{names}: {score}. Παίζετε ακόμα; {url}', names=names, score=score.text(), url=url)
