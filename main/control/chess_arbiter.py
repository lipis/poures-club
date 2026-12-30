"""The room of the arbiter: everything about the World Championship of chess that somebody
has to decide, in one place (/clubs/chess/arbiter/).

Whoever has the job runs it alone, and so can whoever runs the Chess club and the admins
(chess_store.runs). For everybody else there is no such page. What comes next is on top with
one button for it, and under it are the players and the results. Nothing here asks twice:
every tap can be taken back, and what they decide is on the page of the championship for
everybody to read.

The same room has a rehearsal (/clubs/chess/arbiter/demo/), with the players of now and pretend
results, for whoever wants to see how all of it goes before it does. It tells nobody.

What changes by itself in here, who is watching and what is on the boards, is the live part
(site/chess-title.ts), as on the page of the championship."""

from datetime import datetime
import zlib

import flask

import audience
import chess_notify
import chess_store
import chess_title
from chess_title import halves
from i18n import gettext as _
import slam_store

from main import app
from .chess_tour import chips
from .chess_tour import decisions_of
from .chess_tour import EVERY
from .chess_tour import get_title
from .chess_tour import note_of
from .chess_tour import people_of
from .chess_tour import room_of
from .chess_tour import said
from .chess_tour import title_url
from .history import viewer
from .live import no_store
from .team import TeamTapForm
from .team import tapped_or_400

TEN_MINUTES = chess_title.COUNTDOWN
NOW = 'now'
WATCHING = 60  # names, for whoever runs it
DECISIONS = 12  # of the last ones


def arbiter_or_404():
  me = viewer()
  if not chess_store.runs(me):
    flask.abort(404)
  return me


def room_url(title_db, anchor=None):
  ref = chess_store.DEMO if title_db.demo else None
  return flask.url_for('chess_arbiter', ref=ref, _anchor=anchor)


def get_room(ref):
  """The championship that is run from here: the one of now, or the rehearsal."""
  if ref not in (None, 'now', chess_store.DEMO):
    flask.abort(404)
  return get_title(chess_store.DEMO if ref == chess_store.DEMO else None)


###############################################################################
# The room
###############################################################################
@app.route('/clubs/chess/arbiter/', endpoint='chess_arbiter')
@app.route('/clubs/chess/arbiter/<ref>/', endpoint='chess_arbiter')
def arbiter_room(ref=None):
  me = arbiter_or_404()
  if ref == chess_store.DEMO and not chess_store.demo():
    return flask.redirect(flask.url_for('chess_arbiter'))
  title_db, now = get_room(ref), datetime.utcnow()
  phase, field = chess_store.phase(title_db, now), chess_store.field(title_db)
  members = chess_store.by_id()
  people = people_of(title_db, *members)
  places = {row['member'].key.id(): row for row in chess_store.standings(title_db.year)}
  rest = sorted(
    (user_id for user_id in members if user_id not in (field.champion, *field.candidates)),
    key=lambda user_id: (
      places[user_id]['place'] or 0 if user_id in places else 10**6,
      members[user_id].nickname.casefold(),
    ),
  )
  matches = []
  if phase in (chess_store.PLAYING, chess_store.OVER):
    rounds, running = chess_store.rounds(title_db), chess_store.live(title_db) or {}
    for match in chess_title.matches(rounds):
      if match.is_known:
        matches.append(
          dict(
            match=match,
            chips=chips(match, running.get(match.key, ())),
            note=note_of(match),
            is_open=match.state == chess_title.OPEN,
            # Whoever hasn't played yet can still give their place to somebody else.
            can_change=[
              user_id
              for user_id in match.players
              if user_id in field.candidates and not chess_title.has_played(rounds, user_id)
            ],
          )
        )
    matches.sort(key=lambda one: not one['is_open'])
  last = chess_store.last_change(title_db)
  return no_store(
    flask.render_template(
      'chess/arbiter.html',
      html_class='chess-title-page',
      title='Το δωμάτιο του διαιτητή',
      title_db=title_db,
      ref=chess_store.DEMO if title_db.demo else 'now',
      year=title_db.year,
      phase=phase,
      field=field,
      people=people,
      places=places,
      rest=rest,
      said_no=chess_store.said_no(title_db),
      can_draw=chess_title.can_draw(field.candidates, field.champion),
      has_told=bool((title_db.told or {}).get('field')),
      starts=slam_store.to_local(title_db.draw_at) if title_db.draw_at else None,
      matches=matches,
      last=said(last, people) if last else '',
      can_undo=last is not None,
      decisions=decisions_of(title_db, people)[:DECISIONS],
      live=live_of(title_db, me, now)[0],
      mark=mark_of(title_db, now),
      wait=wait_of(title_db, now),
      page=title_url(title_db),
      demo_db=chess_store.demo(),
      arbiter_db=chess_store.arbiter(),
      form=TeamTapForm(),
      halves=halves,
    )
  )


def mark_of(title_db, now):
  """When this changes the rest of the room isn't true any more, and it loads again."""
  return '%s-%d-%d' % (
    chess_store.phase(title_db, now),
    title_db.step,
    len(title_db.games or []),
  )


def wait_of(title_db, now):
  """Seconds to the next question: sooner when the draw is about to begin or to end."""
  if not title_db.draw_at:
    return EVERY
  coming = [
    (when - now).total_seconds() for when in (title_db.draw_at, chess_store.drawn_at(title_db))
  ]
  return min([EVERY] + [seconds + 0.5 for seconds in coming if seconds > 0])


def live_of(title_db, me, now):
  """(who is watching and what is on the boards, seconds to the next question)."""
  running = []
  if chess_store.phase(title_db, now) == chess_store.PLAYING:
    boards = chess_store.live(title_db) or {}
    running = [
      dict(match=match, games=boards[match.key])
      for match in chess_title.matches(chess_store.rounds(title_db))
      if boards.get(match.key)
    ]
  html = flask.render_template(
    'chess/arbiter_live.html',
    crowd=audience.crowd(audience.here(room_of(title_db)), me, WATCHING),
    running=running,
    people=people_of(title_db),
    is_playing=chess_store.phase(title_db, now) == chess_store.PLAYING,
    mark=mark_of(title_db, now),
  )
  return html, wait_of(title_db, now)


@app.route('/clubs/chess/arbiter/<ref>/live/')
def chess_arbiter_live(ref):
  me, title_db, now = arbiter_or_404(), get_room(ref), datetime.utcnow()
  chess_store.look_soon(title_db)
  html, wait = live_of(title_db, me, now)
  tag = '%08x' % zlib.crc32(html.encode('utf-8'))
  is_same = flask.request.args.get('tag') == tag
  response = no_store(('', 204) if is_same else html)
  response.headers['X-Tag'] = tag
  response.headers['X-Wait'] = '%d' % (1000 * wait)
  return response


###############################################################################
# The taps
###############################################################################
def number(name):
  """The number in a field of the form."""
  value = flask.request.form.get(name) or ''
  return int(value) if value.isdigit() else flask.abort(400)


def text(name):
  return flask.request.form.get(name) or ''


def rehearse(title_db, me):
  chess_store.rehearse(me)
  return flask.redirect(flask.url_for('chess_arbiter', ref=chess_store.DEMO))


def tear_down(title_db, me):
  """The rehearsal is over. The real one is never deleted: a new draw is enough."""
  if not title_db.demo:
    flask.abort(400)
  chess_store.delete(title_db)
  return flask.redirect(flask.url_for('chess_arbiter'))


def look(title_db, me):
  count = chess_store.look(title_db)
  flask.flash(
    _('Μπήκε 1 παρτίδα από το chess.com.')
    if count == 1
    else _('Μπήκαν {n} παρτίδες από το chess.com.', n=count)
    if count
    else _('Τίποτα καινούργιο στο chess.com.'),
    category='success' if count else 'info',
  )
  return True


def call(title_db, me):
  if chess_notify.call(title_db):
    flask.flash(_('Το μαθαίνουν τώρα στο κινητό τους.'), category='success')
  return True


def nudge(title_db, me):
  if chess_notify.nudge(title_db, text('match'), me, datetime.utcnow()):
    flask.flash(_('Το μαθαίνουν τώρα στο κινητό τους.'), category='success')
  else:
    flask.flash(_('Τους το θύμισε κάποιος πριν λίγο.'), category='info')
  return True


# What a button does: the name in its address -> fn(championship, who). It returns nothing
# when there was nothing to change, or its own answer.
TAPS = {
  'draw': lambda title_db, me: chess_store.make_draw(
    title_db, chess_store.SOON if text('when') == NOW else TEN_MINUTES, me
  ),
  'cancel': lambda title_db, me: chess_store.cancel_draw(title_db, me),
  'in': lambda title_db, me: chess_store.put_in(title_db, number('player'), me),
  'out': lambda title_db, me: chess_store.take_out(title_db, number('player'), me),
  'champion': lambda title_db, me: chess_store.set_champion(title_db, number('player'), me),
  'swap': lambda title_db, me: chess_store.replace(title_db, number('out'), number('player'), me),
  'result': lambda title_db, me: chess_store.set_result(
    title_db, text('match'), number('number'), text('result') or None, me
  ),
  'rule': lambda title_db, me: chess_store.rule(
    title_db, text('match'), number('player') or None, me
  ),
  'undo': lambda title_db, me: chess_store.undo(title_db, me, number('step')),
  'next': lambda title_db, me: chess_store.play_next(title_db, me),
  'look': look,
  'call': call,
  'nudge': nudge,
  'rehearse': rehearse,
  'tear-down': tear_down,
}
RESULTS = ('', '1-0', '0-1', '1/2-1/2')


@app.route('/clubs/chess/arbiter/<ref>/<what>/', methods=['POST'])
def chess_arbiter_tap(ref, what):
  tapped_or_400()
  me, title_db = arbiter_or_404(), get_room(ref)
  if what not in TAPS or text('result') not in RESULTS:
    flask.abort(404)
  done = TAPS[what](title_db, me)
  if not done:
    flask.flash(_('Κάτι άλλαξε στο μεταξύ, κι αυτό δεν μέτρησε. Δες το ξανά.'), category='warning')
  elif not isinstance(done, bool) and hasattr(done, 'headers'):
    return done
  key = text('match')
  return flask.redirect(room_url(title_db, 'match-' + key if key else None))
