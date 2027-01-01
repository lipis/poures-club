"""The pages of the live matches: opening one, keeping its score and watching it. They are
on Poures TV too, which has the list of them all (tv.py).

The rules of the score are in live_score.py, who may do what in live_store.py and
where everybody stands on the court in live_stage.py. The page of a match and the
one of its chair ask for their live part every few seconds
(/live/<ref>/live/?tag=...), 204 while nothing has changed, and site/live.ts puts
it in place of the one before it. What the umpire says and what the boards write is
in English in every language, as on the tour. Only the voice of the broadcast speaks
Greek too: aloud().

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
from urllib.parse import quote
import zlib

import flask
import flask_wtf
from google.appengine.api import memcache
from google.appengine.ext import ndb
import markupsafe

import audience
import auth
import avatars
import bet_places
import bets
import fans
import former
import gigs
import greek
import i18n
from i18n import gettext as _
import live_demo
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
import push
import replays
import seasons
import slam_notify
import slam_store
import slips
import teams
import tv_follows
import util

from control import og

from main import app
from .contact_pick import Picker
from .contact_pick import Row

SURFACES = ('hard', 'clay', 'grass')
NAME_MAX = 24  # letters of an umpire without an account
ANY = 'any'  # a demo on any court
NAMES = 6  # of the ones who watch, under the eye
BIG = {'match': 'MATCH POINT', 'set': 'SET POINT', 'break': 'BREAK POINT'}

# Why a tap didn't count: the words for the codes of live_score.check() and
# live_store.
ERRORS = {
  'moved': 'Το σκορ άλλαξε από άλλο κινητό. Δες το και ξαναπάτα.',
  'over': 'Ο αγώνας έχει τελειώσει.',
  'not-started': 'Πρώτα διάλεξε ποιος σερβίρει.',
  'no-undo': 'Δεν υπάρχει κάτι να πάρεις πίσω.',
  'no-redo': 'Δεν υπάρχει κάτι να ξαναβάλεις.',
  'score': 'Αυτό το σκορ δεν βγαίνει στο τένις. Ρίξε του άλλη μια ματιά.',
  'taken': 'Αυτός ο κωδικός έληξε. Ζήτα να σου δείξουν τον καινούργιο.',
  'gone': 'Αυτός ο αγώνας δεν υπάρχει πια.',
  'not-yours': 'Το σκορ το κρατάνε οι παίχτες του club και ο διαιτητής.',
  'not-player': 'Διαιτητή βάζει ένας από τους δύο παίχτες ή όποιος τρέχει το τένις.',
  'team': 'Όποιος είναι στο box δεν γίνεται διαιτητής.',
}

# The three ways to keep the score (live_score.py), as the switch has them.
WAYS = {live_score.POINT: 'Πόντοι', live_score.GAME: 'Games', live_score.SET: 'Σετ'}
# What the last tap was, on the button that takes it back.
TAPS = {
  live_score.SERVE: 'Σερβίρει: {name}',
  live_score.POINT: 'Πόντος: {name}',
  live_score.GAME: 'Game: {name}',
  live_score.SET: 'Σετ: {name}',
  live_score.ENDS: 'Αλλαγή μεριάς',
  live_score.SUPER: 'Super tie break',
  live_score.MORE: 'Κι άλλο σετ',
  live_score.FIX: 'Σκορ με το χέρι',
  live_score.HAD: 'Σκορ με το χέρι',
}

# And when somebody else has just said the same (live_score.Already).
ALREADY = {
  live_score.UNDO: '{name} μόλις το πήρε πίσω. Κι άλλο; Ξαναπάτα.',
  'sit': 'Στην καρέκλα μόλις κάθισε: {name}.',
}
SAID = '{name} μόλις έγραψε «{what}». Κι άλλο; Ξαναπάτα.'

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


def chair_link(live_db, name=None):
  """What puts whoever opens it in the umpire's chair. name: what we call somebody without an
  account, so that they have nothing to fill in."""
  path = flask.url_for('live_chair', ref=live_db.ref, k=live_db.token, name=name or None)
  return util.site_root() + path


def chair_chat(live_db, name=None, phone=None):
  """The chair in a WhatsApp message to this number, or to whoever they pick there."""
  names = ' – '.join(player_names(live_db))
  text = _('Είσαι διαιτητής: {names}. Πάτα εδώ και κρατάς το σκορ.', names=names)
  message = quote('%s %s' % (text, chair_link(live_db, name)))
  return '%s?text=%s' % (util.whatsapp_url(phone) or 'https://wa.me/', message)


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
  silent_at = live_store.silent_at(live_db, score)
  if not as_chair and score.pause and not live_score.break_left(score, now):
    score.pause = None
  names = [db.nickname for db in dbs]
  points = score.shown_points()
  sides = [
    {
      'side': side,
      'db': db,
      'name': names[side],
      'flag': teams.flag_of(db),
      'photo': db.avatar_url_size(160),
      'points': points[side],
      'serving': score.serving == side,
      'won': score.winner == side,
      'near': (score.left == side),
    }
    for side, db in enumerate(dbs)
  ]
  is_on, is_over = live_db.status == 'on', live_db.status == 'over'
  ended = None if is_on else live_db.ended if is_over else score.at
  taps = live_score.live_actions(live_db.actions, now if live_db.demo else None)
  return {
    'live_db': live_db,
    'score': score,
    'sides': sides,
    'names': names,
    'columns': columns(score),
    'on': is_on,
    'over': is_over,  # neither: it closed by itself, and nobody has put it on again yet
    'number': taps[-1]['n'] if taps else 0,
    'call': live_score.call(score, names),
    'big': big_text(live_db, score),
    'news': news_text(score),
    'started': epoch(score.started) if score.timed else None,
    'played': live_score.seconds_played(score, now, ended or score.at if not is_on else None),
    'pause': pause_of(score) if is_on else None,
    'warm_until': warm_until(live_db),
    'slam': slam_text(live_db),
    'sign': sign_of(live_db),
    'now': epoch(now),
    'pace': pace_of(taps),
    'silent_at': epoch(silent_at),
  }


def warm_until(live_db):
  """When they serve. A demo knows it already."""
  if live_db.demo and live_db.actions:
    return epoch(live_score.parse(live_db.actions[0]['at']))
  return epoch(live_db.created) + live_score.WARM_UP


def pace_of(taps, last=6):
  """The seconds from one tap to the next, lately: how often there is something new on the
  screen. 0 before there have been a few."""
  times = [live_score.parse(tap['at']) for tap in taps[-last:]]
  return int((times[-1] - times[0]).total_seconds() / (len(times) - 1)) if len(times) > 2 else 0


def columns(score):
  """The sets of the scoreboard: (the two numbers, the small ones of a tie-break,
  who won it), the one they play last, unless nobody knows its games."""
  found = []
  for numbers, one, winner in live_score.shown_sets(score):
    small = one['tiebreak'] if one['tiebreak'] and not one['super'] else None
    # The tour writes the tie-break next to the games of whoever lost it.
    small = [small[side] if small and side != winner else None for side in (0, 1)]
    found.append((numbers, small, winner))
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
    'final': slam['final'],
  }


def sign_of(live_db):
  """What the boards behind the court say: the Slam, or the club."""
  if live_db.off_tour:
    return live_db.sign
  return sign(live_db.slam['name']) if live_db.look else 'POURES CLUB'


def sign(slam_name):
  """The Slam without its year."""
  return greek.capitals(re.sub(r'\s*\d{4}$', '', slam_name))


def stat_rows(score, number=None):
  """The statistics of the match, or of one of its sets, as the page writes them:
  [(group, [row])], where a row has the name, what each side shows and how long its
  bar is."""
  return [
    (_(STAT_GROUPS[group]), [stat_row(key, _(STATS[key]), values, of) for key, values, of in rows])
    for group, rows in live_score.stats(score, number)
  ]


def stat_row(key, name, values, of):
  """One line of them. values: of the two. of: out of how many, or None for how they stand next to
  each other."""

  def side_of(side):
    value = values[side]
    if of is None:
      total = sum(values)
      return {'text': str(value), 'small': '', 'part': 100 * value / total if total else 0}
    out_of = of[side]
    part = 100 * value / out_of if out_of else 0
    text = '%d%%' % round(part) if out_of else '–'
    return {'text': text, 'small': '%d/%d' % (value, out_of), 'part': part}

  mine, theirs = side_of(0), side_of(1)
  best = None if mine['part'] == theirs['part'] else int(mine['part'] < theirs['part'])
  return {'key': key, 'name': name, 'sides': [mine, theirs], 'best': best}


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
  of wide x high, where each set began on it, in percent, and every step for whoever
  points at one."""
  line = score.line
  if len(line) < 5:
    return None
  last = len(line) - 1
  spots = [(wide * index / last, high * (1 - chance)) for index, chance in enumerate(line)]
  path = 'M' + 'L'.join('%.1f %.1f' % spot for spot in spots)
  starts = {0: 1, **dict(score.marks)}
  return {
    'path': path,
    'area': path + 'V%d H0Z' % (high / 2),
    'sets': [(number, 100 * step / last) for step, number in starts.items() if step < last],
    'chance': round(100 * line[-1]),
    'steps': [[round(100 * chance), text] for chance, text in zip(line, score.trail)],
    'wide': wide,
    'high': high,
  }


def before(live_db):
  """How often the two had met before this one, and the sets of each. That is for the tour."""
  if live_db.off_tour:
    return {'count': 0, 'sets': [0, 0], 'last': None}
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
  """Who is asking, as audience.py counts them. The two players are on the court, not in the
  stand, but for the ones of a demo."""
  if user_db and user_db.key in live_db.player_keys and not live_db.demo:
    return None
  return audience.who_asks(user_db)


def stand(here, user_db):
  """The people of the stand: whoever has an account with their face, for the members
  only, and the rest by the number on their ticket. [{'id': one of their own, 'number': for the
  shade of a potato, 'db', 'fan': the number of a fan, who has a scarf on}]"""
  ids = sorted(int(who[1:]) for who in here if who[0] == 'u')
  is_known = live_store.is_member(user_db)
  found = []
  member_dbs = ndb.get_multi([ndb.Key(model.User, user_id) for user_id in ids])
  for number, member_db in enumerate(member_dbs, 1):
    if member_db:
      # Nobody else learns who is who from an address.
      name = 'u%d' % member_db.key.id() if is_known else 'm%d' % number
      db = member_db if is_known else None
      fan = None if member_db.is_player else member_db.fan
      found.append({'id': name, 'number': fan or number, 'db': db, 'fan': fan})
  numbers = sorted(int(who[1:]) for who in here if who[0] == 'f')
  found += [{'id': 'f%d' % fan, 'number': fan, 'db': None, 'fan': fan} for fan in numbers]
  others = len([who for who in here if who[0] == 'v'])
  found += [{'id': 'v%d' % n, 'number': n, 'db': None, 'fan': None} for n in range(others)]
  return found


def names_of(seats, user_db):
  """(the names of who watches, how many more there are) for the line under the eye, or None
  for whoever isn't a member: they only get how many (Lipis, 2026-12-30)."""
  if not live_store.is_member(user_db):
    return None
  names = [one['db'].nickname for one in seats if one['db']][:NAMES]
  return (names, len(seats) - len(names)) if names else None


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


def tag_of(live_db, here, now, pulse):
  """Changes with whatever the live part shows."""
  people = zlib.crc32(','.join(sorted(here)).encode())
  return '%s.%d.%x' % (live_store.version(live_db, now), pulse['chair'], people)


def part(live_db, user_db, now=None, here=None, place='watch', error=None, pulse=None):
  """The live part of a page: that of the match ('watch'), its chair ('chair') or the
  channel ('tv'), which has the screen and leaves everything under it to the page of the
  match. The small window that stays on top of everything ('window') has only the screen, and
  nobody keeps the score in there."""
  now = now or datetime.utcnow()
  here = audience.of_match(live_db) if here is None else here
  pulse = pulse or live_store.pulse(live_db)
  seen = show(live_db, now, place == 'chair')
  counter_db = counter_of(live_db)
  score_replay = importlib.import_module('control.score_replay')
  values = dict(
    seen,
    show=seen,
    tag=tag_of(live_db, here, now, pulse),
    viewers=len(here),
    user_db=user_db,
    place=place,
    umpire=live_store.is_umpire(user_db, live_db),
    umpire_db=umpire_of(live_db),
    is_seated=pulse['chair'],
    counter_db=counter_db,
    helping=helping_text(live_db, not seen['over'], now, counter_db),
    can_tap=place != 'window' and live_store.can_tap(user_db, live_db),
    can_sit=live_store.can_sit(user_db, live_db),
    helps=only_helps(user_db, live_db),
    again=again_text(user_db, live_db, seen['score']) if place != 'window' else '',
    bell=bell_of(user_db, live_db, seen['score']),
    is_fresh=is_fresh(user_db, live_db, now),
    has_replay=seen['over'] and not live_db.demo and replays.is_one(live_db),
    score_replay=score_replay.address(live_db) if seen['over'] else '',
    runs=live_store.runs_club(user_db),
    form=LiveForm(),
    error=words(error, live_db, seen['names']) if error else None,
    already=error if isinstance(error, live_score.Already) else None,
  )
  if values['can_tap']:
    values.update(pad_of(live_db, user_db, seen, now))
  if place == 'chair':
    return flask.render_template('live/pad.html', **values)
  score = seen['score']
  tabs = stat_tabs(score)
  crowd = live_store.crowd(live_db)
  # When it is over, everybody who was there takes a seat again.
  people = set(crowd.people) if seen['over'] else here
  seats = stand(people, user_db)
  return flask.render_template(
    'live/part.html',
    stage=live_stage,
    spots=live_stage.spots(score, is_closed=live_db.status == 'closed'),
    stand=seats,
    watching=names_of(seats, user_db) if seen['on'] else None,
    sees_people=live_store.is_member(user_db),
    # A box shows who of it is here, as far as the stand tells the same to this reader.
    seated={one['db'].key.id() for one in seats if one['db']},
    boxes=boxes(live_db),
    aloud=aloud(score, seen['names']),
    crowd=crowd,
    stats=tabs[0][1] if tabs else [],
    stat_tabs=tabs,
    set_stats=last_set(score),
    ties=live_score.tie_breaks(score),
    book=book_of(score),
    line=chance_line(score),
    longest=live_score.longest_game(score),
    before=before(live_db),
    half_time=seen['on'] and gigs.is_half_time(score),
    match_db=live_db.match_key.get() if live_db.match_key else None,
    story=story_of(live_db, now, len(here)),
    ticket_db=ticket_of(user_db),
    **values,
  )


def aloud(score, names):
  """What the voice of the broadcast may have to say now, for whoever turns the sound on
  (site/live-voice.ts): [(language, words)], the best one first. It is Greek on the Greek
  pages (Lipis, 2026-12-30), and English on the rest and on a phone with no Greek voice."""
  found = [('en', live_score.aloud(score, [greek.latin(name) for name in names], 'en'))]
  if i18n.get_lang() == 'el':
    found.insert(0, ('el', live_score.aloud(score, names, 'el')))
  return found


def umpire_of(live_db):
  """The member in the chair, or None. Somebody without an account is only a name there."""
  return former.members([live_db.umpire_key])[0] if live_db.umpire_key else None


def counter_of(live_db):
  """Whoever keeps the score of the two while nobody is in the chair, or None."""
  key = live_store.counter_key(live_db)
  return key.get() if key else None


def helping_text(live_db, is_on, now, counter_db):
  """'Βοηθάει: Petros', for whoever has tapped lately without being the one who keeps the
  score, or ''. Afterwards it is everybody who did."""
  keys = live_store.helpers(live_db, now - live_store.LATELY if is_on else None)
  names = [db.nickname for db in ndb.get_multi(keys) if db and db != counter_db]
  if not names:
    return ''
  one, many = 'Βοηθάει: {names}', 'Βοηθάνε: {names}'
  if not is_on:
    one, many = 'Βοήθησε: {names}', 'Βοήθησαν: {names}'
  return _(many if len(names) > 1 else one, names=', '.join(names))


def only_helps(user_db, live_db):
  """They may count, and nobody waits for them to: their way in is as quiet as the rest."""
  if live_store.in_charge(user_db, live_db) or live_store.is_umpire(user_db, live_db):
    return False
  return live_store.can_help(user_db, live_db)


def bell_of(user_db, live_db, score):
  """What rings after every set of it (tv_follows.py), for whoever isn't there, or '' when there
  is nothing more to hear."""
  if live_db.status != 'on' or score.winner is not None:
    return ''
  is_there = bool(user_db) and user_db.key in tv_follows.in_it(live_db)
  return '' if is_there else tv_follows.MATCH % live_db.ref


def again_text(user_db, live_db, score):
  """The button that puts the match on again, for whoever may, or '' while it is on."""
  if live_db.status == 'on' or not live_store.keeps(user_db, live_db):
    return ''
  is_theirs = user_db and user_db.key in live_db.player_keys and not live_db.demo
  if score.winner is not None:
    return _('Παίζουμε κι άλλο σετ') if is_theirs else _('Παίζουν κι άλλο σετ')
  return _('Παίζουμε ακόμα') if is_theirs else _('Παίζουν ακόμα')


def is_fresh(user_db, live_db, now):
  """It has just ended, and the two may still be playing: the button is there without asking
  for it. Later it is with the ones that put the score right."""
  if live_db.status != 'over' or not live_store.keeps(user_db, live_db):
    return False
  return now - live_db.ended < live_store.STILL


def offer_for(user_db, live_db):
  """Whoever counts for the two players, for one of them to make the umpire with one
  tap."""
  is_theirs = user_db and user_db.active and user_db.key in live_db.player_keys
  return counter_of(live_db) if is_theirs else None


def words(error, live_db, names):
  """Why a tap didn't count, for whoever tapped."""
  if not isinstance(error, live_score.Already):
    return _(ERRORS.get(error, ERRORS['not-yours']))
  who_db = member_of(error.by)
  name = who_db.nickname if who_db else live_db.umpire or _('Διαιτητής')
  if error.kind in ALREADY:
    return _(ALREADY[error.kind], name=name)
  return _(SAID, name=name, what=tap_text(error.kind, error.side, names))


def member_of(by):
  """Who made a tap, out of its `by`, or None."""
  key = live_store.by_key(by)
  return key.get() if key else None


###############################################################################
# The buttons that keep the score
###############################################################################
def pad_of(live_db, user_db, seen, now):
  """What they are at this moment, on the page of the chair and under the broadcast."""
  score = seen['score']
  by = counts_by(user_db, live_db, score)
  taps = live_store.so_far(live_db, now)
  return {
    'can_appoint': live_store.can_appoint(user_db, live_db),
    'can_delete': live_store.can_delete(user_db, live_db),
    'can_save': live_store.can_save(user_db, live_db),
    'who_sits': live_store.who_sits(live_db),
    'offer_db': offer_for(user_db, live_db),
    'keeper': keeper_of(user_db, live_db),
    'unheard': is_unheard(live_db, umpire_of(live_db)),
    'by': by,
    'ways': [(way, _(name)) for way, name in WAYS.items()],
    'question': question(seen, by),
    'offers': offers(seen, by),
    'last': last_tap(taps, seen['names']),
    'last_db': last_tapper(taps, user_db),
    'can_undo': bool(seen['number']),
    'can_redo': bool(live_score.undone(taps)),
    'plays_itself': len(taps) < len(live_db.actions),
    'courts': demo_courts(live_db.surface) if live_db.demo else [],
    'fix_sets': fix_sets(score),
    'fix_points': fix_points(score),
    'has_points': by == live_score.POINT,
  }


def demo_courts(surface=None):
  """Where a demo can be: [{look, surface, name}]. surface: what it has on the normal court."""
  names = {'': _('Κανονικό'), seasons.FINALS: 'Finals'}
  return [
    {
      'look': look,
      'surface': its_own or surface,
      'name': names[look] if look in names else seasons.name_of(look),
    }
    for look, its_own in live_demo.COURTS.items()
  ]


def is_unheard(live_db, umpire_db):
  """The umpire is a member that no notification can reach: somebody has to tell them."""
  return bool(umpire_db) and not live_db.demo and not push.has_devices(umpire_db)


def keeper_of(user_db, live_db):
  """Who keeps the score while nobody is in the chair, as this phone says it."""
  counter_db = counter_of(live_db)
  if live_db.demo or (user_db and counter_db and user_db.key == counter_db.key):
    return _('Μετράς εσύ')
  if counter_db:
    return _('Μετράει: {name}', name=counter_db.nickname)
  is_theirs = user_db and user_db.key in live_db.player_keys
  return _('Μετράτε οι δύο σας') if is_theirs else _('Μετράνε οι δύο τους')


def counts_by(user_db, live_db, score):
  """What this phone counts, every point, game or set: what they have picked for this match
  (site/live-pad.ts keeps it in a cookie), or else whatever was counted last. At first the
  two players count games, when they change ends, and everybody else the points."""
  ref, _dot, by = (flask.request.cookies.get('live-by') or '').rpartition('.')
  if ref == live_db.ref and by in WAYS:
    return by
  is_theirs = user_db and user_db.key in live_db.player_keys and not live_db.demo
  return score.by or (live_score.GAME if is_theirs else live_score.POINT)


def question(seen, by):
  """What there is to tap at this moment, in one sentence. It is always there."""
  score = seen['score']
  if score.winner is not None:
    return _('Νίκη: {name}', name=seen['names'][score.winner])
  if by == live_score.SET and not score.super:
    return _('Πάτα πώς τελείωσε το {n}ο σετ', n=len(score.sets) + 1)
  if by != live_score.SET and score.server is None:
    return _('Πάτα όποιον σερβίρει') if score.started else _('Πάτα όποιον σερβίρει πρώτος')
  if by == live_score.POINT:
    return _('Πάτα όποιον πήρε τον πόντο')
  if score.super:
    return _('Πάτα όποιον πήρε το super tie break')
  return _('Πάτα όποιον πήρε το tie break') if score.tiebreak else _('Πάτα όποιον πήρε το game')


def tap_text(kind, side, names):
  """What somebody tapped, in two words."""
  return _(TAPS[kind], name=names[side or 0]) if kind in TAPS else ''


def last_tap(taps, names):
  """What the button that takes the last tap back would take, or ''."""
  counted = live_score.live_actions(taps)
  return tap_text(counted[-1]['kind'], counted[-1].get('side'), names) if counted else ''


def last_tapper(taps, user_db):
  """Whose tap that is, or None for one of their own."""
  counted = live_score.live_actions(taps)
  last_db = member_of(counted[-1].get('by')) if counted else None
  return None if user_db and last_db == user_db else last_db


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
  those to come, in case nobody has counted for a while (site/live-fix.ts shows as many as
  they need)."""
  sets = [one['games'] for one in score.sets] + ([score.games] if score.winner is None else [])
  return sets + [[0, 0]] * (score.to_win * 2 - 1 - len(sets))


def fix_points(score):
  """And the points of each, from 0 to 3 for 40 and 4 for the advantage, however many times
  they have been at deuce. In a tie-break they are what they are."""
  if score.tiebreak:
    return score.points
  return [(live_score.CALLS + ['Ad']).index(text) for text in score.shown_points()]


def ticket_of(user_db):
  """The ticket of somebody who has one already. The Tennis club needs none."""
  return fans.in_section(user_db, fans.TENNIS)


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
    live_db = open_live(user_db, keys, surface, flask.request.form.get('slam_id', type=int))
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


def open_live(user_db, player_keys, surface, slam_id=None, counts=True, sets=(0, 0)):
  """These two play now. If they have a match on already it is that one, and if everybody had
  forgotten about it, it goes on. counts: False when they said that it isn't for the Slam.
  sets: those that each has won by now."""
  live_db = live_store.of_players(player_keys)
  if live_db:
    won = dict(zip(player_keys, sets))
    sets = [won[key] for key in live_db.player_keys]
    return live_store.restart(live_db, live_store.by_of(user_db), sets)[0]
  slam = slam_store.safely(live_store.slam_due, player_keys, slam_id) if counts else {}
  return live_store.create(user_db, player_keys, surface, slam, sets)


@app.route('/<int:match_id>/live/', methods=['POST'])
@auth.login_required
def live_match(match_id):
  """A match that is saved already, and they still play it (switch_of())."""
  match_db = model.Match.get_by_id(match_id)
  if not match_db:
    flask.abort(404)
  user_db = me_db()
  if not can_put_on(user_db, match_db):
    flask.abort(403)
  if not LiveForm().validate_on_submit():
    flask.abort(400)
  live_db = live_store.convert(match_db, user_db)
  if is_keeper(user_db, live_db):
    return flask.redirect(flask.url_for('live_chair', ref=live_db.ref))
  return flask.redirect(live_url(live_db))


def can_put_on(user_db, match_db):
  """Whoever may put its score right: of one that somebody kept live that is live_store.keeps(),
  and of the rest whoever can edit it."""
  if not all(ndb.get_multi([match_db.player1_key, match_db.player2_key])):
    return False  # one of the two has left
  live_db = match_db.live_key.get() if match_db.live_key else None
  if live_db:
    return live_store.keeps(user_db, live_db)
  return importlib.import_module('control.match_my').can_change_match(match_db, user_db)[0]


def switch_of(match_db):
  """How a saved match goes on live, on its own page, or None for whoever has no say in it:
  {'live', 'end': where the buttons go, 'on', 'over'}, and 'text' for the one button of a
  player, for as long as they may still be playing."""
  user_db = me_db()
  if not user_db or not can_put_on(user_db, match_db):
    return None
  live_db = match_db.live_key.get() if match_db.live_key else None
  is_open = bool(live_db and live_db.is_open)
  text = ''
  if not live_store.runs_club(user_db):
    if is_open or datetime.utcnow() - match_db.created > live_store.STILL:
      return None
    is_won = max(match_db.player1_sets, match_db.player2_sets) >= live_score.SETS
    text = _('Παίζουμε κι άλλο σετ') if is_won else _('Παίζουμε ακόμα')
  never_stored()
  return {
    'live': flask.url_for('live_match', match_id=match_db.key.id()),
    'end': flask.url_for('live_act', ref=live_db.ref) if is_open else '',
    'on': is_open and live_db.status == 'on',
    'over': not is_open,
    'text': text,
    'form': LiveForm(),
  }


def never_stored():
  """The page that is asked for has a button that puts a match on. Whoever comes back to it
  sees how things are now, and not how they were when they tapped."""

  @flask.after_this_request
  def fresh(response):
    return no_store(response)


@app.route('/live/demo/', methods=['POST'])
@auth.login_required
def live_start_demo():
  """Whoever runs Tennis starts a virtual match, which is on for everybody: two of the crew play a
  final by themselves. look: whose final it is (live_demo.COURTS), ANY of them if they don't say,
  and length: one of live_demo.LENGTHS. It counts for nothing."""
  user_db, form = me_db(), flask.request.form
  if not live_store.runs_club(user_db):
    flask.abort(403)
  look, length = form.get('look', ANY), form.get('length') or live_demo.FAST
  if look == ANY:
    look = random.choice([look for look in live_demo.COURTS if look])
  keys = two_of_the_crew(user_db)
  is_known = look in live_demo.COURTS and length in live_demo.LENGTHS
  if not LiveForm().validate_on_submit() or not keys or not is_known:
    flask.abort(400)
  return flask.redirect(live_url(live_store.create_demo(user_db, keys, look, length)))


def two_of_the_crew(user_db):
  """Any two of the ranking that one can bet on (slips.py). Not whoever asks: they want to put
  something on it, and nobody does on a match of their own."""
  player_dbs = model.User.by_rank()
  found = [db for db in player_dbs if slips.can_be_picked(db) and db.key != user_db.key]
  found = found if len(found) > 1 else player_dbs
  return [db.key for db in random.sample(found, 2)] if len(found) > 1 else None


def demo_form():
  """What the form of a new one has to pick from (live/demo.html), for whoever runs Tennis, or
  None: the finals as demo_courts() has them, and [(length, its name, minutes)]."""
  if not live_store.runs_club(me_db()):
    return None
  names = {'fast': _('Γρήγορος'), 'short': _('Σύντομος'), 'long': _('Μεγάλος')}
  return {
    'courts': [court for court in demo_courts() if court['look']],
    'lengths': [(key, names[key], one.minutes) for key, one in live_demo.LENGTHS.items()],
    'form': LiveForm(),
  }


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
    show=show(live_db, now),
    form=LiveForm(),
  )


def keeps_from_the_start(user_db, live_db):
  """The buttons under the broadcast wait to be asked for, except in a demo, where they are
  what there is to try."""
  return live_db.demo and live_store.can_tap(user_db, live_db)


def share_title(live_db, names, score):
  if live_db.is_open:
    return 'LIVE: %s – %s' % tuple(names)
  return '%s %d–%d %s' % (names[0], *score.sets_won, names[1])


def share_mark(live_db, score):
  """Changes when the picture of a new link does: once, when there is a final score."""
  if live_db.is_open and score.winner is None:
    return 'on'
  return 'over-' + '-'.join('%d.%d' % tuple(numbers) for numbers, _small, _side in columns(score))


def share_text(live_db):
  if live_db.is_open:
    return _('Παίζουν τώρα. Μπες στην κερκίδα και δες το σκορ live.')
  return _('Όλος ο αγώνας, με όλα τα νούμερα.')


@app.route('/live/<ref>/live/')
def live_part(ref):
  """The live part of a page that is open: 204 while nothing has changed."""
  live_db, user_db = live_store.by_ref(ref), me_db()
  now, place = datetime.utcnow(), place_of(flask.request.args)
  if not live_db:
    return say_gone(ref, place)
  is_chair = place == 'chair'
  if is_chair and not has_chair(user_db, live_db):
    say_who_counts(live_db)
    return no_store(('', 403))
  here = audience.of_match(live_db, None if is_chair else viewer_of(user_db, live_db))
  pulse = live_store.pulse(live_db, live_store.is_umpire(user_db, live_db))
  if flask.request.args.get('tag') == tag_of(live_db, here, now, pulse):
    response = no_store(('', 204))
  else:
    response = no_store(part(live_db, user_db, now, here, place, pulse=pulse))
  return with_claps(response, pulse['claps'])


def say_gone(ref, place):
  """For a page that is open when somebody else deletes its match. It gets a 404 and goes to
  Poures TV, which says why. The small window has nowhere to say it."""
  deleted_db, user_db = live_store.deleted_at(ref), me_db()
  if deleted_db and deleted_db.user_key != (user_db and user_db.key) and place != 'window':
    flask.flash(_('Το ματς διαγράφτηκε.'), category='info')
  return no_store(('', 404))


def with_claps(response, claps):
  """How many times the stand has clapped (live_store.clap()), out of the live part: it goes
  on all the time, and nothing else has to change with it."""
  response.headers['X-Claps'] = str(claps)
  return response


@app.route('/live/<ref>/clap/', methods=['POST'])
def live_clap(ref):
  """Somebody in the stand joins the slow clap, for as long as nobody counts."""
  live_db = get_live(ref)
  if not LiveForm().validate_on_submit():
    flask.abort(400)
  silent_at = live_store.silent_at(live_db, live_store.score_of(live_db, datetime.utcnow()))
  is_silent = silent_at and silent_at <= datetime.utcnow()
  times = flask.request.form.get('times', 0, type=int) if is_silent else 0
  return with_claps(no_store(('', 204)), live_store.clap(live_db, times))


live_clap.takes_outsiders = True  # see auth.outsiders_only_watch()


def name_from(values):
  """What we call an umpire without an account."""
  return ' '.join((values.get('name') or '').split())[:NAME_MAX]


def place_of(values):
  """Which page asks for its live part."""
  place = values.get('as')
  return place if place in ('chair', 'tv', 'window') else 'watch'


def has_chair(user_db, live_db):
  """The page of the chair is there while they play, and until somebody puts on again a match
  that has closed by itself. Afterwards the score is put right on the page of the match."""
  return live_db.is_open and live_store.can_tap(user_db, live_db)


@app.route('/live/<ref>/tv/')
def live_tv(ref):
  """The scoreboard again, for the homepage and the list, where it stays small."""
  page = flask.get_template_attribute('live/board.html', 'board')
  return no_store(str(page(show(get_live(ref)))))


@app.route('/live/<ref>/watch/', methods=['POST'])
def live_seen(ref):
  """Somebody has really opened the page: that is one more view and, while the match
  is on, a fan's ticket for whoever isn't in the Tennis club. Answers with the
  ticket. Nobody becomes a fan of a demo."""
  live_db = get_live(ref)
  if not LiveForm().validate_on_submit():
    flask.abort(400)
  user_db = me_db()
  is_player = bool(user_db) and user_db.key in live_db.player_keys and not live_db.demo
  # What opens a page by itself is no fan, and nobody's view.
  if audience.is_robot() or is_player:
    return no_store(('', 204))
  fan_db = fans.watches(user_db, live_db)
  viewer, at_once = None, 0
  if live_db.status == 'on':
    viewer = 'f%d' % fan_db.number if fan_db and not user_db else viewer_of(user_db, live_db)
    at_once = len(audience.of_match(live_db, viewer))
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
  fans.remember(response, fan_db)
  return response


live_seen.takes_outsiders = True  # see auth.outsiders_only_watch()


@app.route('/live/<ref>/qr.svg')
def live_code(ref):
  """The QR code of the stand: whoever scans it is in."""
  live_db = get_live(ref)
  return svg(live_qr.svg(watch_link(live_db), live_db.court), 'public, max-age=3600')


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
  title = '%s · %s' % (i18n.surface_name(live_db.surface), i18n.format_date(day))
  return 'Off tour · %s' % title if live_db.off_tour else title


def short_link(live_db):
  """The address as somebody types it. The one of a demo is too long for that, and it is on the
  channel."""
  url = flask.url_for('tv_home') if live_db.demo else live_url(live_db)
  return util.site_root().split('://')[-1] + url.rstrip('/')


def is_over(seen):
  return seen['score'].winner is not None or seen['over']


def is_crowned(live_db):
  """Whoever wins the final of the Finals gets their crown."""
  return live_db.look == seasons.FINALS and live_db.slam['final']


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
    crowned = is_crowned(live_db)
    data = og.drawn(
      og_live.final_score, sides, seen['columns'], title, live_db.court, link, crowned
    )
  else:
    sides = [{key: side[key] for key in ('name', 'photo', 'flag')} for side in sides]
    title = picture_title(live_db, seen) if seen['slam'] else ''
    data = og.drawn(og_live.poster, sides, title, live_db.court, link, live_db.demo)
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
      (live_db.court, seen['sign']),
      live_store.crowd(live_db).peak,
      short_link(live_db),
      is_crowned(live_db),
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
      (live_db.court, seen['sign']),
      len(audience.of_match(live_db)),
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
@app.route('/live/<ref>/chair/')
def live_chair(ref):
  """Where the score is kept, by the umpire or by the two players. Whoever comes with the
  code of the chair sits in it at once: the page sends the form by itself (live/seat.html),
  as opening an address changes nothing here."""
  live_db = get_live(ref)
  user_db = me_db()
  key = flask.request.args.get('k')
  name = name_from(flask.request.args)
  if key:
    if key == live_db.token:
      live_store.remember(live_db)
    elif not live_store.can_tap(user_db, live_db):
      flask.flash(_(ERRORS['taken']), category='info')
      return flask.redirect(live_url(live_db))
    return flask.redirect(flask.url_for('live_chair', ref=ref, name=name or None))
  if not live_db.is_open:
    return flask.redirect(live_url(live_db))
  can_tap = live_store.can_tap(user_db, live_db)
  has_come_to_sit = live_store.has_link(live_db) or not can_tap
  if has_come_to_sit and live_store.can_sit(user_db, live_db):
    return flask.render_template(
      'live/seat.html',
      html_class='live-chair-page',
      title=' – '.join(player_names(live_db)),
      live_db=live_db,
      sides=show(live_db)['sides'],
      user_db=user_db,
      name=name,
      name_max=NAME_MAX,
      form=LiveForm(),
    )
  if not can_tap:
    if not user_db:
      return flask.redirect(flask.url_for('signin', next=flask.request.path))
    if live_db.has_umpire:
      text = _('Στην καρέκλα είναι ήδη: {name}.', name=umpire_name(live_db))
      flask.flash(text, category='info')
    else:
      flask.flash(_(ERRORS['team' if user_db.outsider else 'not-player']), category='info')
    return flask.redirect(live_url(live_db))
  pulse = live_store.pulse(live_db, live_store.is_umpire(user_db, live_db))
  return flask.render_template(
    'live/chair.html',
    html_class='live-chair-page',
    title=' – '.join(player_names(live_db)),
    live_db=live_db,
    show=show(live_db),
    part=markupsafe.Markup(part(live_db, user_db, place='chair', pulse=pulse)),
    watch_link=watch_link(live_db),
    form=LiveForm(),
  )


def umpire_name(live_db):
  umpire_db = umpire_of(live_db)
  return umpire_db.nickname if umpire_db else live_db.umpire


def say_who_counts(live_db):
  """For whoever had the chair until a moment ago. Their page gets a 403 and goes to the
  broadcast, which says this."""
  if live_db.status != 'on':
    return
  if live_db.has_umpire:
    text = _('Στην καρέκλα είναι τώρα: {name}. Ευχαριστούμε!', name=umpire_name(live_db))
  else:
    text = _('Το σκορ το κρατάνε πάλι οι δύο. Ευχαριστούμε!')
  flask.flash(text, category='success')


@app.route('/live/<ref>/umpire/')
def live_umpire_box(ref):
  """The box that says who the umpire is from now on: the members they can pick, and the code
  of the chair, for somebody who is there. The scripts open it (site/live-pad.ts)."""
  live_db = get_live(ref)
  user_db = me_db()
  if not live_store.can_appoint(user_db, live_db):
    flask.abort(403)
  return no_store(
    flask.render_template(
      'live/umpire.html',
      live_db=live_db,
      names=player_names(live_db),
      user_db=user_db,
      place=place_of(flask.request.args),
      umpire=live_store.is_umpire(user_db, live_db),
      umpires=likely_umpires(user_db, live_db),
      **untold(user_db, live_db),
      drawing=markupsafe.Markup(live_qr.svg(chair_link(live_db), live_db.court, live_qr.UMPIRE)),
      name_max=NAME_MAX,
      form=LiveForm(),
    )
  )


def untold(user_db, live_db):
  """The umpire that somebody has to tell, and the message that does it: {'untold_db',
  'chat'}. Members see each other's phone, so theirs is in it."""
  umpire_db = umpire_of(live_db)
  if not is_unheard(live_db, umpire_db) or umpire_db == user_db:
    return {'untold_db': None}
  phone = umpire_db.phone if user_db and user_db.sees_phone_of(umpire_db) else None
  return {'untold_db': umpire_db, 'chat': chair_chat(live_db, umpire_db.nickname, phone)}


class UmpirePicker(Picker, name='umpire'):
  """Somebody who isn't on the site, out of the contacts of whoever gives them the chair. The
  broadcast says who the umpire is, so a first name is enough."""

  def row(self, contact):
    name = (contact.nickname or contact.first_name)[:NAME_MAX].strip()
    return Row({'name': name, 'phone': contact.phone})


@app.route('/live/<ref>/send/', methods=['POST'])
def live_send_chair(ref):
  """The chair for somebody who isn't on the site, in a WhatsApp message with their name in
  it. Nobody keeps the number."""
  live_db = get_live(ref)
  if not live_store.can_appoint(me_db(), live_db):
    flask.abort(403)
  if not LiveForm().validate_on_submit():
    flask.abort(400)
  form = flask.request.form
  return flask.redirect(chair_chat(live_db, name_from(form), form.get('phone')))


def likely_umpires(user_db, live_db):
  """Who can sit in the chair, the likeliest first: [{'db', 'is_me', 'is_here'}]. Whoever is
  asking, when they don't play, then those who have counted already, whoever opened the match,
  those who are watching and the rest of the Tennis club. Only the members see who the members
  are."""
  if not live_store.is_member(user_db):
    return []
  here = {int(who[1:]) for who in live_store.here(live_db) if who[0] == 'u'}
  keys = [user_db.key, *live_store.helpers(live_db), live_db.user_key]
  keys += [ndb.Key(model.User, user_id) for user_id in sorted(here)]
  keys += [db.key for db in model.User.by_rank()]
  taken = [*live_db.player_keys, live_db.umpire_key]
  dbs = ndb.get_multi([key for key in dict.fromkeys(keys) if key not in taken])
  return [
    {'db': db, 'is_me': db.key == user_db.key, 'is_here': db.key.id() in here}
    for db in dbs
    if live_store.is_member(db)
  ]


@app.route('/live/<ref>/act/', methods=['POST'])
def live_act(ref):
  """A tap. The script gets the live part of its page back, a browser without it goes back
  to the page."""
  is_script = bool(flask.request.headers.get('X-Live'))
  if is_script and not live_store.by_ref(ref):
    return say_gone(ref, place_of(flask.request.form))
  live_db = get_live(ref)
  user_db = me_db()
  if not LiveForm().validate_on_submit():
    flask.abort(400)
  what, _dash, side = flask.request.form.get('do', '').partition('-')
  if what in ('save', 'drop'):
    return end_match(live_db, user_db, what)
  had_chair = has_chair(user_db, live_db)
  was_umpire = live_store.is_umpire(user_db, live_db)
  error = act(live_db, user_db, what, side, flask.request.form)
  live_db = live_store.by_ref(ref) or live_db
  is_there = has_chair(user_db, live_db)
  if was_umpire and only_helps(user_db, live_db):
    is_there = False  # they could still help, but they have just left
  if is_script:
    place = place_of(flask.request.form)
    if place == 'chair' and not is_there:
      say_who_counts(live_db)
      return no_store(('', 403))
    return no_store(part(live_db, user_db, place=place, error=error))
  if error:
    flask.flash(words(error, live_db, player_names(live_db)), category='danger')
  elif had_chair and not is_there:
    say_who_counts(live_db)
  if what == 'still' and not is_keeper(user_db, live_db):
    is_there = False  # whoever runs Tennis has put it on for others, and goes to see it
  url = flask.url_for('live_chair', ref=ref) if is_there else live_url(live_db)
  return flask.redirect(url)


def act(live_db, user_db, what, side, form):
  """One tap on the score or on the chair: the button says `do=point-0`, what it
  does and whose it is. Returns why it doesn't count (words()), or None."""
  by = live_store.by_of(user_db)
  if what == 'sit':
    if not live_store.can_sit(user_db, live_db):
      return 'taken' if live_db.has_umpire else 'not-yours'
    return live_store.sit(live_db, user_db, name_from(form) or 'Umpire', form.get('instead'))[1]
  if not live_store.can_tap(user_db, live_db):
    return 'not-yours'
  if what in ('appoint', 'stand') and not live_store.can_appoint(user_db, live_db):
    return 'not-player'
  if what == 'stand':
    return live_store.stand(live_db, by)[1]
  if what == 'appoint':
    umpire_db = model.User.get_by_id(int(side)) if side.isdecimal() else None
    is_free = live_store.is_member(umpire_db) and umpire_db.key not in live_db.player_keys
    # An umpire without an account has seen no members to pick from.
    if not is_free or not live_store.is_member(user_db):
      return 'not-player'
    return live_store.appoint(live_db, umpire_db, user_db)[1]
  if what == 'here':
    return live_store.still_here(live_db, by)[1]
  if what == 'surface':
    return live_store.set_surface(live_db, side, by)[1] if side in SURFACES else 'not-yours'
  if what == 'still':
    return live_store.restart(live_db, by)[1]
  if what == 'alone' and live_db.demo:
    return live_store.play_on(live_db, by)[1]
  if what == 'court' and live_db.demo:
    look = '' if side == 'normal' else side
    is_one = look in live_demo.COURTS
    return live_store.move_demo(live_db, look, by)[1] if is_one else 'not-yours'
  press = live_store.Press(
    by=by,
    seen=form.get('seen', type=int),
    sure=form.get('sure', type=int),
    mark=(form.get('mark') or '')[:16],
  )
  if what in ('undo', 'redo'):
    return live_store.undo(live_db, press, redo=what == 'redo')[1]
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
  return live_store.tap(live_db, what, press, user_db, **values)[1]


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
  """Saves the match as it stands, or deletes it."""
  if what == 'drop' and live_store.can_delete(user_db, live_db):
    return drop(live_db, user_db)
  if what == 'drop' and live_store.in_charge(user_db, live_db):
    # Somebody has counted a whole set since they opened the page.
    flask.flash(_('Έχει ήδη τελειωμένο σετ. Αποθήκευσέ τον.'), category='warning')
    return flask.redirect(flask.url_for('live_chair', ref=live_db.ref))
  if not live_db.is_open:
    return flask.redirect(live_url(live_db))
  if what == 'drop' or not live_store.can_save(user_db, live_db):
    flask.abort(403)
  if not live_store.score_of(live_db, datetime.utcnow()).started and not live_db.match_key:
    return drop(live_db, user_db)  # there is nothing to save, or to look at
  match_db, found, error = live_store.finish(live_db, live_store.by_of(user_db))
  if match_db and not match_db.live_key:
    # It was only put on, and nobody counted anything: it is what it was before.
    return flask.redirect(flask.url_for('match_view', match_id=match_db.key.id()))
  if error:
    flask.flash(_(ERRORS[error]), category='warning')
  elif match_db:
    text = _('Ο αγώνας καταγράφηκε. Η βαθμολογία ενημερώνεται σε λίγα δευτερόλεπτα.')
    flask.flash(text, category='success')
  if found:
    flask.flash(slam_notify.saved_text(found), category='info')
  return flask.redirect(live_url(live_db))


###############################################################################
# Deleting one
###############################################################################
def drop(live_db, user_db):
  """It is off the air, and whoever did it goes on to what else there is."""
  if live_db.demo:
    live_store.erase(live_db)  # there is always another one
    flask.flash(_('Το ματς διαγράφτηκε.'), category='success')
  else:
    delete(live_db, user_db)
  return flask.redirect(flask.url_for('tv_home'))


def delete(live_db, user_db, with_match=False):
  """Deletes a match, and says so with the one tap that brings it back. An umpire without an
  account has none."""
  deleted_db = live_store.delete(live_db, user_db, with_match)
  text = _('Το ματς διαγράφτηκε.')
  if deleted_db and deleted_db.stays:
    text = _('Η μετάδοση διαγράφτηκε. Το αποτέλεσμα είναι όπως ήταν πριν.')
  elif deleted_db and deleted_db.match:
    text = _('Το ματς διαγράφτηκε, μαζί με το αποτέλεσμα.')
  if deleted_db and user_db:
    undo_url = flask.url_for('live_restore', live_id=live_db.key.id())
    util.flash_undo(text, _('Αναίρεση'), undo_url)
  else:
    flask.flash(text, category='success')


@app.route('/live/<int:live_id>/restore/', methods=['POST'])
@auth.login_required
def live_restore(live_id):
  """The Undo of whoever deleted a match. Later the admins can still do it, from Admin >
  Forgotten matches."""
  if not LiveForm().validate_on_submit():
    flask.abort(400)
  user_db, deleted_db = me_db(), model.DeletedLive.get_by_id(live_id)
  if deleted_db:  # or else it's a second tap
    if not user_db.admin and deleted_db.user_key != user_db.key:
      flask.abort(403)
    live_store.restore(deleted_db)
  live_db = get_live(str(live_id))
  if is_keeper(user_db, live_db):
    return flask.redirect(flask.url_for('live_chair', ref=live_db.ref))
  return flask.redirect(live_url(live_db))


###############################################################################
# The header, on every page
###############################################################################
def live_now():
  """The match that is on, for the header of every page and for the homepage: their own, or
  the one with the most people watching. On the page of a match it is another one that is on
  at the same time, as at a Slam. Never breaks a page."""
  if 'live_now' not in flask.g:
    try:
      flask.g.live_now = _live_now()
    except Exception:
      app.logger.exception('live.now failed')
      flask.g.live_now = None
  return flask.g.live_now


def _live_now():
  here = seen_here()
  on_dbs = live_store.on() or [demo_now()]
  live_dbs = [live_db for live_db in on_dbs if live_db and live_db.ref != here]
  if not live_dbs:
    # Theirs, that everybody forgot: it is one tap away from going on.
    live_dbs = [live_db for live_db in on_hold(only_mine=True) if live_db.ref != here]
  if not live_dbs:
    return None
  user_db, now = me_db(), datetime.utcnow()

  def place(one):
    return is_keeper(user_db, one), not one.off_tour, len(live_store.here(one))

  live_db = max(live_dbs, key=place)
  viewers = len(audience.of_match(live_db))
  # It opens the chair for whoever keeps the score, and the stand for the rest.
  is_mine = is_keeper(user_db, live_db)
  url = flask.url_for('live_chair', ref=live_db.ref) if is_mine else live_url(live_db)
  seen = show(live_db, now)
  playing = playing_in([db for db in live_dbs if db.counts], now)
  parts = [live_db.ref, live_store.version(live_db, now), str(viewers), *playing]
  return dict(
    seen,
    viewers=viewers,
    url=url,
    mine=is_mine,
    more=len(live_dbs) - 1,
    stake=stake(seen['score'], seen['pause']) if seen['on'] else None,
    playing=playing,
    tag='.'.join(parts),
    here=here,
  )


def playing_in(live_dbs, now):
  """The usernames of whoever is on court in these matches, for the small mark in the
  ranking (ranking.html). Once somebody has won nobody plays, also while the match waits
  to be saved."""
  still = undecided(live_dbs, now)
  user_dbs = ndb.get_multi([key for live_db in still for key in live_db.player_keys])
  return sorted(user_db.username for user_db in user_dbs if user_db)


def undecided(live_dbs, now):
  on_dbs = [live_db for live_db in live_dbs if live_db.status == 'on']
  return [live_db for live_db in on_dbs if live_store.score_of(live_db, now).winner is None]


def is_keeper(user_db, live_db):
  """The score of this match is theirs to keep: the two players, the umpire or, with nobody in
  the chair, whoever opened it or counts."""
  if live_db.demo or live_store.only_watches(user_db):
    return False
  counters = [] if live_db.has_umpire else [live_db.user_key, live_store.counter_key(live_db)]
  keys = live_db.player_keys + counters
  return live_store.is_umpire(user_db, live_db) or bool(user_db and user_db.key in keys)


def on_hold(only_mine=False):
  """The matches that have closed by themselves, for whoever can put them on again with one
  tap: their own, and for whoever runs Tennis every one of them."""
  user_db = me_db()
  can = is_keeper if only_mine else live_store.keeps
  return [live_db for live_db in live_store.closed() if can(user_db, live_db)]


def holds():
  """The same as show() has them, for the homepage. Never breaks it."""
  try:
    user_db, now = me_db(), datetime.utcnow()
    my_key = user_db and user_db.key  # an umpire may have no account
    found = [dict(show(db, now), theirs=my_key in db.player_keys) for db in on_hold()]
    if found:
      never_stored()
    return found
  except Exception:
    app.logger.exception('live.holds failed')
    return []


def on_court():
  """{the id of whoever plays right now: where to watch it}, for their own page and those of
  their team. Never breaks a page."""
  if 'on_court' not in flask.g:
    try:
      still = undecided(live_store.on(), datetime.utcnow())
      flask.g.on_court = {key.id(): live_url(db) for db in still for key in db.player_keys}
    except Exception:
      app.logger.exception('live.on_court failed')
      flask.g.on_court = {}
  return flask.g.on_court


def seen_here():
  """The match on the page that is open, or on the one that asks for its header
  (tv_header.py)."""
  if flask.request.endpoint == 'tv_header':
    return flask.request.args.get('here', '')
  if flask.request.endpoint == 'live_watch':
    return flask.request.view_args.get('ref', '')
  return flask.g.get('on_air', '')  # the page of the channel (tv.py)


def demo_now(encore=False):
  """The demo, for as long as it plays: the header and the channel have it for everybody, as they
  have a real match. It never takes the place of a poker night, but for whoever started it. Once
  it is on hold it is only for whoever can put it on again. encore: and its winner for a while,
  on the channel."""
  from .tv_header import has_night

  user_db, now = me_db(), datetime.utcnow()
  live_db = live_store.demo_open()
  if not live_db or not (user_db and live_db.user_key == user_db.key) and has_night(user_db):
    return None
  score = live_store.score_of(live_db, now)
  if score.winner is not None:
    return live_db if encore and now - score.at < live_store.ENCORE else None
  is_there = live_db.status == 'on' or not encore and live_store.runs_club(user_db)
  return live_db if is_there else None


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
  live_holds=holds,
  live_switch_of=switch_of,
  live_clock=clock_text,
  live_url=live_url,
  live_demo_form=demo_form,
)
