"""The pages of the live matches: opening one, keeping its score and watching it. They are
on Poures TV too, which has the list of them all (tv.py).

The rules of the score are in live_score.py, who may do what in live_store.py and
where everybody stands on the court in live_stage.py. The page of a match and the
one of its chair ask for their live part every few seconds
(/live/<ref>/live/?tag=...), 204 while nothing has changed, and site/live.ts puts
it in place of the one before it. What the umpire says and what the boards write is
in English in every language, as on the tour.

The score is kept in two places: on the page of the chair, two halves as big as a
phone, and right under the broadcast, for whoever may and wants to see it as well
(live/pad.html and live/strip.html, with the same buttons: offers()). They count
points, games or sets, and whoever holds the phone changes that at any moment.
"""

from datetime import datetime
from datetime import UTC
import importlib
import random
import re
import zlib

import flask
import flask_wtf
from google.appengine.api import memcache
from google.appengine.ext import ndb
import markupsafe

import auth
import avatars
import bet_places
import bets
import former
import greek
import i18n
from i18n import gettext as _
import live_qr
import live_score
import live_stage
import live_store
import live_story
import match_cache
import match_photos
import model
import og_live
import press
import slam_notify
import slam_store
import teams
import util

from control import og

from main import app

SURFACES = ('hard', 'clay', 'grass')
NAME_MAX = 24  # letters of an umpire without an account
DEMO = 'live-demo'  # flask.session[DEMO]: the demo this browser has started
# What opens a page by itself is no fan, and nobody's view.
ROBOTS = re.compile('bot|crawl|spider|preview', re.IGNORECASE)
BIG = {'match': 'MATCH POINT', 'set': 'SET POINT', 'break': 'BREAK POINT'}

# Why a tap didn't count: the words for the codes of live_score.check() and
# live_store.
ERRORS = {
  'moved': 'Το σκορ άλλαξε από άλλο κινητό. Δες το και ξαναπάτα.',
  'over': 'Ο αγώνας έχει τελειώσει.',
  'not-started': 'Πρώτα διάλεξε ποιος σερβίρει.',
  'no-undo': 'Δεν υπάρχει κάτι να πάρεις πίσω.',
  'no-redo': 'Δεν υπάρχει κάτι να ξαναβάλεις.',
  'no-set': 'Δεν έχει τελειώσει κανένα σετ ακόμα.',
  'score': 'Αυτό το σκορ δεν βγαίνει στο τένις. Ρίξε του άλλη μια ματιά.',
  'taken': 'Η καρέκλα πιάστηκε μόλις τώρα.',
  'gone': 'Αυτός ο αγώνας δεν υπάρχει πια.',
  'not-yours': 'Το σκορ το κρατάνε οι δύο παίχτες και ο διαιτητής.',
  'not-player': 'Διαιτητή βάζει ένας από τους δύο παίχτες.',
  'team': 'Όποιος είναι στο box δεν γίνεται διαιτητής.',
}

# The three ways to keep the score (live_score.py), as the switch has them.
WAYS = {live_score.POINT: 'Πόντοι', live_score.GAME: 'Games', live_score.SET: 'Σετ'}

STATS = {
  'break_saved': 'Break points που σώθηκαν',
  'held': 'Games στο σερβίς τους',
  'return_won': 'Πόντοι στην υποδοχή',
  'break_won': 'Break points που κερδήθηκαν',
  'points_won': 'Όλοι οι πόντοι',
  'serve_won': 'Πόντοι στο σερβίς τους',
  'set_points': 'Set points',
  'match_points': 'Match points',
  'row_points': 'Πόντοι στη σειρά',
  'games_won': 'Games',
  'row_games': 'Games στη σειρά',
}
STORY_STATS = ('break_won', 'points_won', 'held', 'games_won', 'row_games')
SET_STATS = ('points_won', 'serve_won', 'return_won', 'break_won')
STAT_GROUPS = {'serve': 'Σερβίς', 'return': 'Υποδοχή', 'points': 'Πόντοι'}


class LiveForm(flask_wtf.FlaskForm):
  """Only the CSRF token. It lasts for days: a match goes on for hours."""

  class Meta:
    csrf_time_limit = 7 * 24 * 60 * 60  # seconds


###############################################################################
# Helpers
###############################################################################
def me_db():
  """Whoever is signed in. Somebody from a player's team too (teams.py): they have a
  seat in the stand, and nothing here is for them but to watch."""
  user_db = auth.account_db()
  return user_db if user_db and user_db.key else None


def get_live(ref):
  live_db = live_store.by_ref(ref)
  if not live_db:
    flask.abort(404)
  return live_db


def live_url(live_db, **kwargs):
  return flask.url_for('live_watch', ref=live_db.ref, **kwargs)


def watch_link(live_db):
  """The address that goes in the QR code and in a message."""
  return util.site_root() + live_url(live_db)


def chair_link(live_db):
  path = flask.url_for('live_chair', ref=live_db.ref, k=live_db.token)
  return util.site_root() + path


def epoch(value):
  """A naive UTC time as the scripts read it."""
  return int(value.replace(tzinfo=UTC).timestamp()) if value else None


def clock_text(seconds):
  """1:42:07, or 42:07 in the first hour."""
  hours, rest = divmod(int(seconds), 3600)
  text = '%02d:%02d' % divmod(rest, 60)
  return '%d:%s' % (hours, text) if hours else text


def no_store(response):
  response = flask.make_response(response)
  response.headers['Cache-Control'] = 'no-store'
  return response


def player_names(live_db):
  return [db.nickname for db in former.members(live_db.player_keys)]


###############################################################################
# What there is to see
###############################################################################
def show(live_db, now=None, as_chair=False):
  """Everything the pages say about a match, worked out once from its taps. For the stand
  a break is over when its time is up: the next tap can be a whole game or a whole set
  away, and the two wouldn't sit on their benches all through it."""
  now = now or datetime.utcnow()
  dbs = former.members(live_db.player_keys)
  score = live_store.score_of(live_db, now, live_db.chance)
  if not as_chair and score.pause and not live_score.break_left(score, now):
    score.pause = None
  names = [db.nickname for db in dbs]
  points = score.shown_points()
  sides = [
    {
      'side': side,
      'db': db,
      'name': names[side],
      'flag': getattr(db, 'country', ''),
      'photo': db.avatar_url_size(160),
      'points': points[side],
      'serving': score.serving == side,
      'won': score.winner == side,
      'near': (score.left == side),
    }
    for side, db in enumerate(dbs)
  ]
  is_on = live_db.status == 'on'
  taps = live_score.live_actions(live_db.actions, now if live_db.demo else None)
  return {
    'live_db': live_db,
    'score': score,
    'sides': sides,
    'names': names,
    'columns': columns(score),
    'on': is_on,
    'number': taps[-1]['n'] if taps else 0,
    'call': live_score.call(score, names),
    'spoken': live_score.call(score, [greek.latin(name) for name in names]),
    'big': big_text(live_db, score),
    'news': news_text(score),
    'started': epoch(score.started) if score.timed else None,
    'played': live_score.seconds_played(score, now, None if is_on else live_db.ended or score.at),
    'pause': pause_of(score) if is_on else None,
    'warm_until': epoch(live_db.created) + live_score.WARM_UP,
    'slam': slam_text(live_db),
    'now': epoch(now),
    'pace': pace_of(taps),
  }


def pace_of(taps, last=6):
  """The seconds from one tap to the next, lately: how often there is something new on the
  screen. 0 before there have been a few."""
  times = [live_score.parse(tap['at']) for tap in taps[-last:]]
  return int((times[-1] - times[0]).total_seconds() / (len(times) - 1)) if len(times) > 2 else 0


def columns(score):
  """The sets of the scoreboard: (the two numbers, the small ones of a tie-break,
  who won it), the one they play last, unless nobody knows its games."""
  found = []
  for one in score.sets:
    numbers = live_score.set_result(one, 0)
    small = one['tiebreak'] if one['tiebreak'] and not one['super'] else None
    # The tour writes the tie-break next to the games of whoever lost it.
    loser = live_score.other(one['winner'])
    small = [small[side] if small and side == loser else None for side in (0, 1)]
    found.append((numbers, small, one['winner']))
  if score.winner is None and not score.super and score.has_games:
    found.append((score.games, [None, None], None))
  return found


def big_text(live_db, score):
  """'2 BREAK POINTS', 'DEUCE 3': what the next point is worth, or None."""
  big = score.big_point()
  if big:
    what, side, count = big
    text = BIG[what]
    if what == 'match' and (live_db.slam or {}).get('final'):
      text = 'CHAMPIONSHIP POINT'
    return {'what': what, 'side': side, 'text': '%d %sS' % (count, text) if count > 1 else text}
  if score.at_deuce:
    text = 'DEUCE' if score.deuce == 1 else 'DEUCE %d' % score.deuce
    return {'what': 'deuce', 'side': None, 'text': text}
  return None


def news_text(score):
  """What just happened, for the scoreboard, or None."""
  event = score.event or {}
  kind = event.get('kind')
  if kind == live_score.GAME:
    if score.tiebreak:
      return 'TIE-BREAK'
    return 'BREAK' if event.get('broke') else 'GAME'
  return {'set': 'SET', 'match': 'GAME, SET & MATCH', live_score.SUPER: 'SUPER TIE-BREAK'}.get(kind)


def pause_of(score):
  """The break they are in: what it is, when it ends, and how long it is."""
  if not score.pause:
    return None
  start = epoch(score.pause['at'])
  return {
    'kind': score.pause['kind'],
    'turned': score.turned,
    'until': start + score.pause['seconds'],
    'seconds': score.pause['seconds'],
  }


def slam_text(live_db):
  slam = live_db.slam
  if not slam:
    return None
  label, blanks = slam['round']
  return {
    'name': slam['name'],
    'round': _(label, **blanks),
    'url': flask.url_for('slam_view', ref=slam['id']),
    'final': slam['final'],
  }


def stat_rows(score, number=None):
  """The statistics of the match, or of one of its sets, as the page writes them:
  [(group, [row])], where a row has the name, what each side shows and how long its
  bar is."""

  def side_of(values, of, side):
    value = values[side]
    if of is None:
      total = sum(values)
      return {'text': str(value), 'small': '', 'part': 100 * value / total if total else 0}
    out_of = of[side]
    part = 100 * value / out_of if out_of else 0
    text = '%d%%' % round(part) if out_of else '–'
    return {'text': text, 'small': '%d/%d' % (value, out_of), 'part': part}

  found = []
  for group, rows in live_score.stats(score, number):
    lines = []
    for key, values, of in rows:
      mine, theirs = side_of(values, of, 0), side_of(values, of, 1)
      best = None if mine['part'] == theirs['part'] else int(mine['part'] < theirs['part'])
      lines.append({'key': key, 'name': _(STATS[key]), 'sides': [mine, theirs], 'best': best})
    found.append((_(STAT_GROUPS[group]), lines))
  return found


def stat_tabs(score):
  """The match, and each of its sets once there are two: [(name, [(group, [row])])]."""
  tabs = [(_('Αγώνας'), stat_rows(score))]
  started = len(score.sets) + bool(score.winner is None and (any(score.games) or any(score.points)))
  if started > 1:
    tabs += [(_('Σετ {n}', n=number + 1), stat_rows(score, number)) for number in range(started)]
  return [(name, groups) for name, groups in tabs if groups]


def last_set(score):
  """The main numbers of the set that has just ended, for the screen of the break."""
  if len(score.sets) < 2:
    return []  # the same as the whole match
  groups = stat_rows(score, len(score.sets) - 1)
  return [row for _group, rows in groups for row in rows if row['key'] in SET_STATS]


def book_of(score):
  """Point by point, the last set and its last game first: [(set number, its
  result, [game])]."""
  found = []
  for number in range(len(score.sets), -1, -1):
    games = [game for game in score.book if game['set'] == number]
    if games:
      done = score.sets[number] if number < len(score.sets) else None
      found.append({'number': number + 1, 'done': done, 'games': games[::-1]})
  return found


def chance_line(score, wide=600, high=160):
  """Side 0's chance to win, from the first point to the last: an SVG path in a box
  of wide x high, where each set ended on it, in percent, and every step for whoever
  points at one."""
  line = score.line
  if len(line) < 5:
    return None
  step = wide / (len(line) - 1)
  spots = [(index * step, high * (1 - chance)) for index, chance in enumerate(line)]
  path = 'M' + 'L'.join('%.1f %.1f' % spot for spot in spots)
  starts = [0] + score.marks
  return {
    'path': path,
    'area': path + 'V%d H0Z' % (high / 2),
    'sets': [100 * mark / (len(line) - 1) for mark in starts if mark < len(line) - 1],
    'chance': round(100 * line[-1]),
    'steps': [[round(100 * chance), text] for chance, text in zip(line, score.trail)],
    'wide': wide,
    'high': high,
  }


def before(live_db):
  """How often the two had met before this one, and the sets of each."""
  dbs = former.members(live_db.player_keys)
  match_dbs, mine, theirs = importlib.import_module('control.h2h').h2h_record(*dbs)
  older = [match_db for match_db in match_dbs if match_db.key != live_db.match_key]
  for match_db in match_dbs:
    if match_db.key == live_db.match_key:
      first = match_db.player1_key == live_db.player1_key
      mine -= match_db.player1_sets if first else match_db.player2_sets
      theirs -= match_db.player2_sets if first else match_db.player1_sets
  return {'count': len(older), 'sets': [mine, theirs], 'last': older[0] if older else None}


###############################################################################
# Who is in the stand
###############################################################################
def viewer_of(user_db, live_db):
  """Who is asking, as live_store.here() counts them. The two players are on the
  court, not in the stand."""
  if user_db and user_db.key in live_db.player_keys:
    return None
  if user_db:
    return 'u%d' % user_db.key.id()
  fan_db = live_store.my_fan(None)
  if fan_db:
    return 'f%d' % fan_db.number
  visitor = (flask.request.values.get('v') or '')[:16]
  return 'v:' + visitor if visitor else None


def stand(here, user_db):
  """The people of the stand: members with their face, for the members only, whoever is
  in a team from outside with theirs, which everybody knows, and the rest by the number on
  their ticket."""
  ids = sorted(int(who[1:]) for who in here if who[0] == 'u')
  sees_faces = live_store.is_member(user_db)
  found = []
  member_dbs = ndb.get_multi([ndb.Key(model.User, user_id) for user_id in ids])
  for member_db in member_dbs:
    if member_db:
      is_known = sees_faces or member_db.outsider
      found.append({'db': member_db if is_known else None, 'fan': member_db.fan})
  found += [{'db': None, 'fan': int(who[1:])} for who in sorted(here) if who[0] == 'f']
  found += [{'db': None, 'fan': None} for who in here if who[0] == 'v']
  return found


def boxes(live_db):
  """Who is in the team of each of the two, as in teams.box(). Every phone in the stand
  asks for the page all the time, so it is looked up again only every few minutes."""
  key = 'live:boxes:%s' % live_db.key.id()
  found = memcache.get(key)
  if found is None:
    found = [
      [(job.worker.key, job.db.role) for job in teams.box(db)]
      for db in former.members(live_db.player_keys)
    ]
    memcache.set(key, found, time=300)
  dbs = {db.key: db for db in ndb.get_multi([key for box in found for key, _role in box]) if db}
  return [
    [{'worker': dbs[key], 'role': teams.role_of(role)} for key, role in box if key in dbs]
    for box in found
  ]


def tag_of(live_db, here, now):
  """Changes with whatever the live part shows."""
  people = zlib.crc32(','.join(sorted(here)).encode())
  return '%s.%x' % (live_store.version(live_db, now), people)


def part(live_db, user_db, now=None, here=None, place='watch', error=None):
  """The live part of a page: that of the match ('watch'), its chair ('chair') or the
  channel ('tv'), which has the screen and leaves everything under it to the page of the
  match."""
  now = now or datetime.utcnow()
  here = live_store.here(live_db) if here is None else here
  seen = show(live_db, now, place == 'chair')
  values = dict(
    seen,
    show=seen,
    tag=tag_of(live_db, here, now),
    viewers=len(here),
    user_db=user_db,
    place=place,
    can_tap=live_store.can_tap(user_db, live_db),
    can_sit=live_store.can_sit(user_db, live_db),
    error=_(ERRORS.get(error, ERRORS['not-yours'])) if error else None,
  )
  if values['can_tap']:
    values.update(pad_of(live_db, user_db, seen, now))
  if place == 'chair':
    return flask.render_template('live/pad.html', **values)
  score = seen['score']
  tabs = stat_tabs(score)
  crowd = live_store.crowd(live_db)
  # When it is over, everybody who was there takes a seat again.
  people = here if seen['on'] else set(crowd.people)
  seats = stand(people, user_db)
  return flask.render_template(
    'live/part.html',
    stage=live_stage,
    spots=live_stage.spots(score),
    stand=seats,
    # A box shows who of it is here, as far as the stand tells the same to this reader.
    seated={one['db'].key.id() for one in seats if one['db']},
    boxes=boxes(live_db),
    crowd=crowd,
    stats=tabs[0][1] if tabs else [],
    stat_tabs=tabs,
    set_stats=last_set(score),
    ties=live_score.tie_breaks(score),
    book=book_of(score),
    line=chance_line(score),
    longest=live_score.longest_game(score),
    before=before(live_db),
    umpire_db=former.members([live_db.umpire_key])[0] if live_db.umpire_key else None,
    opener_db=opener_of(live_db),
    match_db=live_db.match_key.get() if live_db.match_key else None,
    story=story_of(live_db, now, len(here)),
    ticket_db=ticket_of(user_db),
    **values,
  )


def opener_of(live_db):
  """Whoever keeps the score of a match they don't play in, or None."""
  if live_db.demo or live_db.user_key in live_db.player_keys:
    return None
  return live_db.user_key.get()


def offer_for(user_db, live_db):
  """Whoever counts for the two players, for one of them to make the umpire with one
  tap, until there has been one."""
  if live_db.has_umpire or not live_store.can_appoint(user_db, live_db):
    return None
  had_umpire = any(action.get('chair') for action in live_db.actions)
  return None if had_umpire else opener_of(live_db)


###############################################################################
# The buttons that keep the score
###############################################################################
def pad_of(live_db, user_db, seen, now):
  """What they are at this moment, on the page of the chair and under the broadcast."""
  score = seen['score']
  by = counts_by(user_db, live_db, score)
  taps = live_store.so_far(live_db, now)
  return {
    'form': LiveForm(),
    'umpire': live_store.is_umpire(user_db, live_db),
    'can_appoint': live_store.can_appoint(user_db, live_db),
    'offer_db': offer_for(user_db, live_db),
    'watch_link': watch_link(live_db),
    'by': by,
    'ways': [(way, _(name)) for way, name in WAYS.items()],
    'question': question(score, by),
    'offers': offers(seen, by),
    'can_undo': bool(seen['number']),
    'can_redo': bool(live_score.undone(taps)),
    'still_on': live_store.can_go_on(live_db, now),
    'plays_itself': len(taps) < len(live_db.actions),
    'fix_sets': fix_sets(score),
    'fix_points': fix_points(score) if by == live_score.POINT and score.winner is None else [],
  }


def counts_by(user_db, live_db, score):
  """What this phone counts, every point, game or set: what they have picked for this match
  (site/live-pad.ts keeps it in a cookie), or else whatever was counted last. At first the
  two players count games, when they change ends, and everybody else the points."""
  ref, _dot, by = (flask.request.cookies.get('live-by') or '').rpartition('.')
  if ref == live_db.ref and by in WAYS:
    return by
  is_theirs = user_db and user_db.key in live_db.player_keys and not live_db.demo
  return score.by or (live_score.GAME if is_theirs else live_score.POINT)


def question(score, by):
  """What the two halves answer, when it isn't plain, or None."""
  if score.winner is not None:
    return None
  if by == live_score.SET:
    return None if score.super else _('Πώς τελείωσε το {n}ο σετ;', n=len(score.sets) + 1)
  if score.server is None:
    return _('Ποιος σερβίρει;') if score.started else _('Ποιος σερβίρει πρώτος;')
  return None


def offers(seen, by):
  """What each of the two has on their half: {'do': what the button sends, 'number', 'word'}.
  For a whole set it is 'results', every way that it can end, and once somebody has won
  only the number of their sets."""
  score = seen['score']
  found = []
  for side in (0, 1):
    offer = {'do': None, 'number': '', 'word': '', 'results': []}
    if score.winner is not None:
      offer['number'] = str(score.sets_won[side])
    elif by == live_score.SET and not score.super:
      offer['results'] = set_results(score, side)
    elif by == live_score.SET:
      offer.update(do='set-%d-10' % side, word=_('Πήρε το super tie break'))
    elif score.server is None:
      offer.update(do='serve-%d' % side, word=_('Σερβίρει'))
    elif by == live_score.POINT:
      points = seen['sides'][side]['points']
      offer.update(do='point-%d' % side, number=points, word=_('Πόντος'))
    elif score.super:
      offer.update(do='game-%d' % side, word=_('Πήρε το super tie break'))
    else:
      word = _('Πήρε το tie break') if score.tiebreak else _('Πήρε το game')
      offer.update(do='game-%d' % side, number=str(score.games[side]), word=word)
    found.append(offer)
  return found


def set_results(score, side):
  """[(what the button sends, the games of `side`, those of the other, whether the set can
  still end like that)]."""
  still = live_score.results(score, side)
  return [
    ('set-%d-%d%d' % (side, *way), *way, list(way if side == 0 else way[::-1]) in still)
    for way in live_score.RESULTS
  ]


def fix_sets(score):
  """The sets of the box for the score by hand: those so far, the one they play and
  those to come, in case nobody has counted for a while."""
  sets = [one['games'] for one in score.sets] + ([score.games] if score.winner is None else [])
  return sets + [[0, 0]] * (score.to_win * 2 - 1 - len(sets))


def fix_points(score):
  """And the points it offers, in the order of their numbers."""
  if score.tiebreak:
    return [str(points) for points in range(max(score.tiebreak * 2, *score.points) + 1)]
  return live_score.CALLS + ['Ad']


def ticket_of(user_db):
  """The ticket of somebody who has one already. The Tennis club needs none."""
  return None if user_db and user_db.is_player else live_store.my_fan(user_db)


###############################################################################
# Opening one
###############################################################################
@app.route('/live/')
def live_home():
  """The matches live on the channel now (tv.py), which shows them all."""
  return flask.redirect(flask.url_for('tv_home'))


@app.route('/live/new/', methods=['GET', 'POST'])
@auth.login_required
def live_new():
  user_db = me_db()
  if not live_store.is_member(user_db):
    flask.abort(403)
  form = LiveForm()
  player_dbs = model.User.by_rank()
  known = {db.key.id(): db for db in player_dbs}
  if form.validate_on_submit():
    ids = flask.request.form.getlist('player', type=int)
    surface = flask.request.form.get('surface')
    if len(set(ids)) != 2 or not set(ids) <= set(known) or surface not in SURFACES:
      flask.abort(400)
    keys = [known[user_id].key for user_id in ids]
    live_db = live_store.of_players(keys) or live_store.create(
      user_db, keys, surface, flask.request.form.get('slam_id', type=int)
    )
    return flask.redirect(flask.url_for('live_chair', ref=live_db.ref))
  return flask.render_template(
    'live/new.html',
    html_class='live-new',
    title='Live',
    form=form,
    players=player_dbs,
    picked=likely_pair(user_db, known),
    surface=user_db.last_surface or 'hard',
    slam_id=flask.request.args.get('slam_id', type=int),
  )


@app.route('/live/demo/', methods=['POST'])
@auth.login_required
def live_start_demo():
  """A match that plays itself, for whoever runs Tennis: two of the best players, on any
  surface. It counts for nothing, and nobody finds it but whoever started it (my_demo)
  and whoever they give its link to."""
  user_db = me_db()
  if not live_store.runs_club(user_db):
    flask.abort(403)
  player_dbs = model.User.by_rank(8)
  if not LiveForm().validate_on_submit() or len(player_dbs) < 2:
    flask.abort(400)
  keys = [db.key for db in random.sample(player_dbs, 2)]
  live_db = live_store.create_demo(user_db, keys, random.choice(SURFACES))
  flask.session[DEMO] = live_db.ref
  return flask.redirect(live_url(live_db))


def likely_pair(user_db, known):
  """The two players to start from: me and whoever the link names, or whoever I
  played last. Somebody who doesn't play picks both."""
  me = user_db.key
  if me.id() not in known:
    return []
  versus = flask.request.args.get('vs', type=int)
  if versus not in known or versus == me.id():
    last_dbs = match_cache.player_matches(me)[:1]
    keys = {last_dbs[0].player1_key, last_dbs[0].player2_key} - {me} if last_dbs else set()
    versus = next((key.id() for key in keys if key.id() in known), None)
  return [me.id()] + ([versus] if versus else [])


###############################################################################
# Watching
###############################################################################
@app.route('/live/<ref>/')
def live_watch(ref):
  live_db = get_live(ref)
  user_db = me_db()
  now = datetime.utcnow()
  names = player_names(live_db)
  score = live_store.score_of(live_db, now)
  return flask.render_template(
    'live/watch.html',
    html_class='live-page',
    title=' – '.join(names),
    share_title=share_title(live_db, names, score),
    description=share_text(live_db),
    og_image=flask.url_for('live_share', ref=live_db.ref, v=share_mark(live_db, score)),
    live_db=live_db,
    part=markupsafe.Markup(part(live_db, user_db, now)),
    is_keeping=keeps_from_the_start(user_db, live_db),
    watch_link=watch_link(live_db),
    story=story_of(live_db, now, 0),
    stage=live_stage,
    names=names,
    form=LiveForm(),
  )


def keeps_from_the_start(user_db, live_db):
  """The buttons under the broadcast wait to be asked for, except in a demo, where they are
  what there is to try."""
  return live_db.demo and live_store.can_tap(user_db, live_db)


def share_title(live_db, names, score):
  if live_db.status == 'on':
    return 'LIVE: %s – %s' % tuple(names)
  return '%s %d–%d %s' % (names[0], *score.sets_won, names[1])


def share_mark(live_db, score):
  """Changes when the picture of a new link does: once, when there is a final score."""
  if live_db.status == 'on' and score.winner is None:
    return 'on'
  return 'over-' + '-'.join('%d.%d' % tuple(numbers) for numbers, _small, _side in columns(score))


def share_text(live_db):
  if live_db.status == 'on':
    return _('Παίζουν τώρα. Μπες στην κερκίδα και δες το σκορ live.')
  return _('Όλος ο αγώνας, με όλα τα νούμερα.')


@app.route('/live/<ref>/live/')
def live_part(ref):
  """The live part of a page that is open: 204 while nothing has changed."""
  live_db = get_live(ref)
  user_db = me_db()
  now, place = datetime.utcnow(), place_of(flask.request.args)
  if place == 'chair' and not has_chair(user_db, live_db):
    flask.abort(403)
  viewer = None if place == 'chair' else viewer_of(user_db, live_db)
  here = live_store.here(live_db, viewer)
  if flask.request.args.get('tag') == tag_of(live_db, here, now):
    return no_store(('', 204))
  return no_store(part(live_db, user_db, now, here, place))


def place_of(values):
  """Which page asks for its live part."""
  place = values.get('as')
  return place if place in ('chair', 'tv') else 'watch'


def has_chair(user_db, live_db):
  """The page of the chair is there while they play. Afterwards the score is put right on
  the page of the match."""
  return live_db.status == 'on' and live_store.can_tap(user_db, live_db)


@app.route('/live/<ref>/tv/')
def live_tv(ref):
  """The scoreboard again, for the homepage and the list, where it stays small."""
  page = flask.get_template_attribute('live/board.html', 'board')
  return no_store(str(page(show(get_live(ref)))))


@app.route('/live/<ref>/watch/', methods=['POST'])
def live_seen(ref):
  """Somebody has really opened the page: that is one more view and, while the match
  is on, a fan's ticket for whoever isn't in the Tennis club. Answers with the
  ticket."""
  live_db = get_live(ref)
  if not LiveForm().validate_on_submit():
    flask.abort(400)
  user_db = me_db()
  is_robot = ROBOTS.search(flask.request.user_agent.string)
  if live_db.demo or is_robot or (user_db and user_db.key in live_db.player_keys):
    return no_store(('', 204))
  fan_db = live_store.fan_for(user_db, live_db)
  viewer, at_once = None, 0
  if live_db.status == 'on':
    viewer = 'u%d' % user_db.key.id() if user_db else 'f%d' % fan_db.number
    at_once = len(live_store.here(live_db, viewer))
  try:
    live_store.count_view(live_db.key, viewer, at_once)
  except Exception:
    # Everybody came at the same moment. The ticket matters more than the number.
    app.logger.exception('live.view failed')
  if not fan_db:
    return no_store(('', 204))
  response = no_store(
    flask.render_template('live/ticket.html', ticket_db=fan_db, user_db=user_db, live_db=live_db)
  )
  live_store.set_fan_cookie(response, fan_db)
  return response


live_seen.takes_outsiders = True  # see auth.outsiders_only_watch()


@app.route('/live/<ref>/qr.svg')
def live_code(ref):
  """The QR code of the stand: whoever scans it is in."""
  live_db = get_live(ref)
  return svg(live_qr.svg(watch_link(live_db), live_db.surface), 'public, max-age=3600')


def svg(text, cache):
  response = flask.make_response(text)
  response.headers['Content-Type'] = 'image/svg+xml; charset=utf-8'
  response.headers['Cache-Control'] = cache
  return response


###############################################################################
# The pictures: of the link, and for a story
###############################################################################
def picture_sides(seen, over):
  """The two of them, as og_live.py and live_story.py draw them."""
  photos = avatars.many([side['db'] for side in seen['sides']])
  has_points = not over and seen['score'].has_points
  return [
    {
      'name': side['name'],
      'photo': og.face(photos, side['db']),
      'flag': side['flag'],
      'serving': side['serving'] and not over,
      'points': side['points'] if has_points else None,
      'won': side['won'] if seen['score'].winner is not None else None,
    }
    for side in seen['sides']
  ]


def picture_title(live_db, seen):
  """The line on top of the scoreboard: the tournament, the bet that it is for, or the
  surface and the day."""
  slam = seen['slam']
  if slam:
    return '%s · %s' % (slam['name'], slam['round'])
  if not live_db.demo and bets.can_see(me_db()):
    place = bets.playing_for(live_db)
    if place:
      prize = bet_places.FOODS[bet_places.PLACES[place].food].prize
      return 'The Bet · %s' % _(prize)
  day = slam_store.local_date(seen['score'].started or live_db.created)
  return '%s · %s' % (i18n.surface_name(live_db.surface), i18n.format_date(day))


def short_link(live_db):
  """The address as somebody types it. The one of a demo is nobody else's."""
  url = flask.url_for('tv_home') if live_db.demo else live_url(live_db)
  return util.site_root().split('://')[-1] + url.rstrip('/')


def is_over(seen):
  return seen['score'].winner is not None or not seen['on']


@app.route('/live/<ref>/share.jpg')
def live_share(ref):
  """The picture of the link in a chat. A chat keeps the first one that it gets, so while
  they play there is no score on it (og_live.py)."""
  live_db = get_live(ref)
  seen = show(live_db)
  over = is_over(seen)
  sides, link = picture_sides(seen, over), short_link(live_db)
  if over:
    title = picture_title(live_db, seen)
    data = og.drawn(og_live.final_score, sides, seen['columns'], title, live_db.surface, link)
  else:
    sides = [{key: side[key] for key in ('name', 'photo', 'flag')} for side in sides]
    title = picture_title(live_db, seen) if seen['slam'] else ''
    data = og.drawn(og_live.poster, sides, title, live_db.surface, link, live_db.demo)
  return og.jpg(data, 300)


@app.route('/live/<ref>/story.jpg')
def live_story_picture(ref):
  """The tall picture of the match as it is now, for a story or a post (live_story.py).
  lang: the language it is written in, download: sent as a file to keep."""
  live_db = get_live(ref)
  if flask.request.args.get('lang') in i18n.LANGUAGES:
    flask.g.lang = flask.request.args.get('lang')
  seen = show(live_db)
  score, over = seen['score'], is_over(seen)
  sides, title = picture_sides(seen, over), picture_title(live_db, seen)
  minutes = int(seen['played']) // 60
  clock = '%d:%02d' % divmod(minutes, 60) if score.started else 'WARM-UP'
  if score.started and not score.timed:
    clock = ''  # nobody knows when they started
  if over:
    data = og.drawn(
      live_story.final,
      sides,
      seen['columns'],
      title,
      clock,
      story_stats(score),
      live_db.surface,
      live_store.crowd(live_db).peak,
      short_link(live_db),
    )
  else:
    big = seen['big']
    data = og.drawn(
      live_story.live,
      sides,
      seen['columns'],
      title,
      clock,
      (big['what'], big['side'], big['text']) if big and big['what'] in BIG else None,
      live_db.surface,
      len(live_store.here(live_db)),
      short_link(live_db),
      live_db.demo,
    )
  response = og.jpg(data, 86400 if over else 60)
  if flask.request.args.get('download'):
    response.headers['Content-Disposition'] = 'attachment; filename="%s"' % story_file(live_db)
  return response


def story_stats(score):
  """A few numbers for the picture of a match that is over: [(name, [side 0's, side 1's],
  whose is better)]."""
  found = {
    key: (values, of) for _group, rows in live_score.stats(score) for key, values, of in rows
  }
  best = {row['key']: row['best'] for _group, rows in stat_rows(score) for row in rows}
  picked = []
  for key in [key for key in STORY_STATS if key in found][:3]:
    values, of = found[key]
    # Of all the points everybody knows how many there were: it's the two together.
    out_of = of and key != 'points_won'
    texts = ['%d/%d' % (values[side], of[side]) if out_of else str(values[side]) for side in (0, 1)]
    picked.append((_(STATS[key]), texts, best[key]))
  return picked


def story_file(live_db):
  """The name that the picture is saved under."""
  names = [util.slugify(greek.latin(name)) for name in player_names(live_db)]
  return '-'.join([name for name in names if name] + ['live']) + '.jpg'


def story_of(live_db, now, viewers):
  """The addresses of the story picture, for its box (macro/story.html). They change with
  whatever it shows. Once the match is over, and it was for a bet or somebody added a photo or
  told the press something, it is the one of its page, which has them on it."""
  match_db = live_db.match_key.get() if live_db.status == 'over' and live_db.match_key else None
  if match_db:
    page = importlib.import_module('control.match')
    if page.bet_of(match_db) or match_photos.of(match_db) or press.of(match_db):
      return page.story_of(match_db)
  version = '%s-%d' % (live_store.version(live_db, now), viewers)
  args = {'ref': live_db.ref, 'lang': i18n.get_lang(), 'v': version}
  return {
    'url': flask.url_for('live_story_picture', **args),
    'download': flask.url_for('live_story_picture', **args, download=1),
    'file': story_file(live_db),
  }


###############################################################################
# The chair
###############################################################################
@app.route('/live/<ref>/chair.svg')
def live_chair_code(ref):
  """The QR code of the umpire's chair, for the two players to show."""
  live_db = get_live(ref)
  if not live_store.can_appoint(me_db(), live_db):
    flask.abort(403)
  return svg(live_qr.svg(chair_link(live_db), live_db.surface), 'no-store')


@app.route('/live/<ref>/chair/')
def live_chair(ref):
  """Where the score is kept, by the umpire or by the two players."""
  live_db = get_live(ref)
  user_db = me_db()
  key = flask.request.args.get('k')
  if key:
    if key == live_db.token:
      live_store.remember(live_db)
    return flask.redirect(flask.url_for('live_chair', ref=ref))
  if live_db.status != 'on':
    return flask.redirect(live_url(live_db))
  if not live_store.can_tap(user_db, live_db) and not live_store.can_sit(user_db, live_db):
    if not user_db:
      return flask.redirect(flask.url_for('signin', next=flask.request.path))
    if live_db.has_umpire:
      flask.flash(_('Στην καρέκλα κάθεται ήδη κάποιος.'), category='info')
    else:
      flask.flash(_(ERRORS['team' if user_db.outsider else 'not-player']), category='info')
    return flask.redirect(live_url(live_db))
  can_tap = live_store.can_tap(user_db, live_db)
  can_appoint = can_tap and live_store.can_appoint(user_db, live_db)
  return flask.render_template(
    'live/chair.html',
    html_class='live-chair-page',
    title=' – '.join(player_names(live_db)),
    live_db=live_db,
    names=player_names(live_db),
    user_db=user_db,
    part=markupsafe.Markup(part(live_db, user_db, place='chair')) if can_tap else None,
    can_appoint=can_appoint,
    umpires=likely_umpires(live_db) if can_appoint else [],
    name_max=NAME_MAX,
    form=LiveForm(),
  )


def likely_umpires(live_db):
  """Who one of the two can pick for the chair: whoever opened the match first, then
  those who are watching, then the rest of the Tennis club."""
  here = live_store.here(live_db)
  opener_db = opener_of(live_db)
  user_dbs = [db for db in model.User.by_rank() if db.active and db.key != live_db.user_key]
  user_dbs.sort(key=lambda db: 'u%d' % db.key.id() not in here)
  user_dbs = ([opener_db] if opener_db else []) + user_dbs
  return [db for db in user_dbs if db.key not in live_db.player_keys]


@app.route('/live/<ref>/act/', methods=['POST'])
def live_act(ref):
  """A tap. The script gets the live part of its page back, a browser without it goes back
  to the page."""
  live_db = get_live(ref)
  user_db = me_db()
  if not LiveForm().validate_on_submit():
    flask.abort(400)
  what, _dash, side = flask.request.form.get('do', '').partition('-')
  if what in ('save', 'drop'):
    return end_match(live_db, user_db, what)
  error = act(live_db, user_db, what, side, flask.request.form)
  live_db = live_store.by_ref(ref) or live_db
  if flask.request.headers.get('X-Live'):
    place = place_of(flask.request.form)
    if place == 'chair' and not has_chair(user_db, live_db):
      return no_store(('', 403))
    return no_store(part(live_db, user_db, place=place, error=error))
  if error:
    flask.flash(_(ERRORS.get(error, ERRORS['not-yours'])), category='danger')
  is_there = has_chair(user_db, live_db)
  url = flask.url_for('live_chair', ref=ref) if is_there else live_url(live_db)
  return flask.redirect(url)


def act(live_db, user_db, what, side, form):
  """One tap on the score or on the chair: the button says `do=point-0`, what it
  does and whose it is. Returns an error code, or None."""
  if what == 'sit':
    if not live_store.can_sit(user_db, live_db):
      return 'taken' if live_db.has_umpire else 'not-yours'
    name = ' '.join((form.get('name') or '').split())[:NAME_MAX]
    return live_store.sit(live_db, user_db, name or 'Umpire')[1]
  if not live_store.can_tap(user_db, live_db):
    return 'not-yours'
  if what in ('appoint', 'stand'):
    is_mine = what == 'stand' and live_store.is_umpire(user_db, live_db)
    if not is_mine and not live_store.can_appoint(user_db, live_db):
      return 'not-player'
    if what == 'stand':
      return live_store.stand(live_db)[1]
    umpire_db = model.User.get_by_id(int(side)) if side.isdecimal() else None
    if not live_store.is_member(umpire_db) or umpire_db.key in live_db.player_keys:
      return 'not-player'
    return live_store.appoint(live_db, umpire_db)[1]
  if what == 'surface':
    return live_store.set_surface(live_db, side)[1] if side in SURFACES else 'not-yours'
  if what == 'still':
    return live_store.go_on(live_db)[1]
  if what == 'alone' and live_db.demo:
    return live_store.play_on(live_db)[1]
  seen, mark = form.get('seen', -1, type=int), (form.get('mark') or '')[:16]
  if what in ('undo', 'redo'):
    return live_store.undo(live_db, seen, mark, redo=what == 'redo')[1]
  if what not in live_score.KINDS:
    return 'moved'  # a page that has been open since before the site changed
  values = {}
  side, _dash, games = side.partition('-')
  if side in ('0', '1'):
    values['side'] = int(side)
  if what == live_score.SET and games.isdecimal() and len(games) == 2:
    # The winner's games first, as they say it.
    values['games'] = [int(number) for number in (games if side == '0' else games[::-1])]
  if what == live_score.SERVE and form.get('left') in ('0', '1'):
    values['left'] = int(form['left'])
  if what == live_score.FIX:
    values = typed_score(form, live_store.score_of(live_db, datetime.utcnow()))
  return live_store.tap(live_db, what, seen, mark, user_db, **values)[1]


def typed_score(form, score):
  """What the box for the score by hand says."""
  mine, theirs = form.getlist('mine', type=int), form.getlist('theirs', type=int)
  sets = [list(games) for games in zip(mine, theirs)]
  points = [form.get(name, 0, type=int) for name in ('point0', 'point1')]
  return {
    'sets': live_score.typed_sets(score, sets),
    'points': points,
    'server': form.get('server', type=int),
  }


def end_match(live_db, user_db, what):
  """Saves the match as it stands, or forgets that it ever started."""
  if live_db.status != 'on':
    return flask.redirect(live_url(live_db))
  if not live_store.can_tap(user_db, live_db):
    flask.abort(403)
  if what == 'drop':
    is_saved = live_db.match_key or live_store.score_of(live_db, datetime.utcnow()).sets
    if is_saved and not live_db.demo:
      flask.flash(_('Έχει ήδη τελειωμένο σετ. Αποθήκευσέ τον.'), category='warning')
      return flask.redirect(flask.url_for('live_chair', ref=live_db.ref))
    live_store.delete(live_db)
    flask.flash(_('Ο αγώνας έφυγε, σαν να μην ξεκίνησε ποτέ.'), category='info')
    return flask.redirect(flask.url_for('tv_home'))
  match_db, found, error = live_store.finish(live_db, user_db.key if user_db else None)
  if error:
    flask.flash(_(ERRORS[error]), category='warning')
  elif match_db:
    text = _('Ο αγώνας καταγράφηκε. Η βαθμολογία ενημερώνεται σε λίγα δευτερόλεπτα.')
    flask.flash(text, category='success')
  if found:
    flask.flash(slam_notify.saved_text(found), category='info')
  return flask.redirect(live_url(live_db))


###############################################################################
# The header, on every page
###############################################################################
def live_now():
  """The match that is on, for the header of every page and for the homepage: the one
  with the most people watching. On the page of a match it is another one that is on at
  the same time, as at a Slam. Never breaks a page."""
  if 'live_now' not in flask.g:
    try:
      flask.g.live_now = _live_now()
    except Exception:
      app.logger.exception('live.now failed')
      flask.g.live_now = None
  return flask.g.live_now


def _live_now():
  here = seen_here()
  live_dbs = [live_db for live_db in live_store.on() if live_db.ref != here]
  if not live_dbs:
    live_dbs = [live_db for live_db in [my_demo()] if live_db and live_db.ref != here]
  if not live_dbs:
    return None
  counts = {live_db.key: len(live_store.here(live_db)) for live_db in live_dbs}
  live_db = max(live_dbs, key=lambda live_db: counts[live_db.key])
  user_db = me_db()
  now = datetime.utcnow()
  # It opens the chair for whoever keeps the score, and the stand for the rest.
  keepers = live_db.player_keys + [live_db.umpire_key or live_db.user_key]
  is_mine = bool(user_db and user_db.key in keepers and not live_db.demo)
  url = flask.url_for('live_chair', ref=live_db.ref) if is_mine else live_url(live_db)
  seen = show(live_db, now)
  return dict(
    seen,
    viewers=counts[live_db.key],
    url=url,
    mine=is_mine,
    more=len(live_dbs) - 1,
    stake=stake(seen['score'], seen['pause']),
    tag='%s.%s.%d' % (live_db.ref, live_store.version(live_db, now), counts[live_db.key]),
    here=here,
  )


def seen_here():
  """The match on the page that is open, or on the one that asks for its header."""
  if flask.request.endpoint == 'live_header':
    return flask.request.args.get('here', '')
  if flask.request.endpoint == 'live_watch':
    return flask.request.view_args.get('ref', '')
  return flask.g.get('on_air', '')  # the page of the channel (tv.py)


def my_demo(encore=False):
  """The demo that this browser has started, for as long as it plays: so its header shows
  what everybody's does in a real match. Nobody else's does (Lipis, 2026-12-27: "it's
  always the demo for the captains and for the admins"). encore: and its winner for a
  while, on the channel."""
  ref = flask.session.get(DEMO)
  if not ref:
    return None
  live_db, now = live_store.by_ref(ref), datetime.utcnow()
  if live_db and live_db.status == 'on' and live_store.runs_club(me_db()):
    score = live_store.score_of(live_db, now)
    if score.winner is None:
      return live_db
    if now - score.at < live_store.ENCORE:
      return live_db if encore else None
  flask.session.pop(DEMO)
  return None


def stake(score, pause):
  """What the header writes in turns with LIVE, when there is something: (its kind, its
  two lines). As short as it gets: the board of the broadcast has all of it."""
  big = score.big_point()
  if score.winner is not None:
    return 'over', ('FINAL', 'SCORE')
  if not score.started:
    return 'rest', ('WARM', 'UP')
  if big:
    what, _side, count = big
    word = BIG[what].split()[0]
    return what, ('%d %s' % (count, word), 'POINTS') if count > 1 else (word, 'POINT')
  if score.at_deuce:
    return 'rest', ('DEUCE', str(score.deuce) if score.deuce > 1 else '')
  if pause:
    return 'rest', ('SET', 'BREAK') if pause['kind'] == 'set' else ('CHANGE', 'OF ENDS')
  if score.tiebreak:
    return 'rest', ('TIE', 'BREAK')
  return None


app.jinja_env.globals.update(
  live_now=live_now,
  live_here=seen_here,
  live_clock=clock_text,
  live_url=live_url,
)


@app.route('/live/header/')
def live_header():
  """What the header shows of the match that is on, for a page that stays open: 204 while
  nothing has changed, and empty when nothing is on."""
  seen = live_now()
  if flask.request.args.get('tag', '') == (seen['tag'] if seen else ''):
    return no_store(('', 204))
  if not seen:
    return no_store('')
  return no_store(flask.render_template('bit/tune_in.html', live=seen))
