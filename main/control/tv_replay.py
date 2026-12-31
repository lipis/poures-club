"""A match again on Poures TV, point by point (replays.py says which ones can be).

Everything is worked out here, and the screen only plays it (site/tv-replay.ts). film() is what
it gets: the match every time that the score stood still, with what is on the board, who stands
where, what the umpire said and who wins the point that comes. A point takes some seconds, a
little longer when it decides something, so a whole match is over in a few minutes. The rally
itself nobody has written down: next to the others it is as long as they took for it, by the
clock of whoever counted.

Fast forward is for whoever has seen it: the points fly by, and the ones that decided something
are still played as they were. The highlights are those alone.

The court and the scoreboard are the ones of the broadcast (templates/live/), so a final on clay
is on clay again. A match of a Slam has its score again as well, without the court
(score_replay.py)."""

from datetime import datetime
import statistics

import flask
from google.appengine.api import memcache

import config
import former
import i18n
import live_score
import live_stage
import live_store
import replays
from i18n import gettext as _

from . import live

from main import app

# Seconds. The first two are how long the ball is in the air (site/live-stage.ts).
SERVE, SHOT = 0.43, 0.52
READY = 0.3  # before the serve
WALK = 0.8  # the same, when they have changed places
SEEN = 0.85  # the new score, before the next point
HEARD = 0.9  # and longer, when it decided something
SET_OVER = 3.6  # on their benches
THE_END = 9  # the winner and the confetti
TALL = 1.72  # meters, as in templates/live/stage.html
STILL = 1.8  # the score that a point of the highlights made
LENGTH = 480  # in all: a longer match is played a little faster
SHOTS = 6  # in a rally, at most
CLIPS = 14  # points in the highlights, at most
BIG = ('match', 'set', 'break')  # what a point can decide, the most first
OURS = ('benches', 'gap', 'is_new', 'news', 'played')  # of a moment, and nothing for the screen
KEPT = 3600
ON_THE_SHELF = 12


###############################################################################
# The match, every time that the score stood still
###############################################################################
def moments(live_db):
  """[{'sets', 'ties', 'won', 'points', 'serves', 'tag': the board, 'news': what has just happened,
  'big': what the next point is worth, 'says': the umpire, 'spots': where they stand, 'benches':
  and where they sit, after a set, 'set': its number, from 0, 'over', 'is_new': a game begins,
  'played': the seconds since the first serve, 'wins': who wins the next point, 'gap': the
  seconds that it took, or None}]"""
  names = [db.nickname for db in former.members(live_db.player_keys)]
  score, found, before = live_score.Score(), [], None
  for action in live_score.live_actions(live_db.actions):
    count = sum(score.count['points'])
    score.apply(action)
    if not score.started:
      continue
    at = live_score.parse(action['at'])
    now = moment(live_db, score, names, at)
    if sum(score.count['points']) == count:
      # Nobody has won anything: somebody said who serves, or that they play on.
      found[-1:] = [now]
    else:
      gap = (at - before).total_seconds() if not found[-1]['is_new'] else None
      found[-1].update(wins=score.book[-1]['points'][-1]['side'], gap=gap)
      found.append(now)
    before = at
  return found


def moment(live_db, score, names, at):
  columns, pause, is_new = live.columns(score), score.pause, not any(score.points)
  is_break = bool(pause and pause['kind'] == 'set')
  benches = live_stage.spots(score) if is_break else None
  # Between two games nobody sits down: there is no time for that here.
  score.pause = None
  spots = live_stage.spots(score)
  score.pause = pause
  return {
    'sets': [list(numbers) for numbers, _small, _winner in columns],
    'ties': [small for _numbers, small, _winner in columns],
    'won': [winner for _numbers, _small, winner in columns],
    'points': score.shown_points(),
    'serves': score.serving,
    'big': live.big_text(live_db, score),
    'tag': tag_of(score),
    'news': live.news_text(score) or '',
    'says': live_score.call(score, names),
    'spots': spots,
    'benches': benches,
    'set': min(len(score.sets), len(columns) - 1),
    'over': score.winner is not None,
    'is_new': is_new,
    'played': live_score.seconds_played(score, at),
    'wins': None,
    'gap': None,
  }


def tag_of(score):
  """What is under the scoreboard, when the next point isn't worth more than any other."""
  if score.winner is not None:
    return 'GAME, SET & MATCH'
  if score.tiebreak:
    return 'SUPER TIE-BREAK' if score.super else 'TIE-BREAK'
  return ''


def is_big(one):
  return one['wins'] is not None and bool(one['big']) and one['big']['what'] in BIG


def clips(found):
  """The numbers of the moments whose point decided something. Of too many, the ones that
  decided the most."""

  def worth(number):
    one = found[number]
    is_taken = one['big']['side'] == one['wins']
    return BIG.index(one['big']['what']), not is_taken, -number

  return sorted(sorted(filter(lambda n: is_big(found[n]), range(len(found))), key=worth)[:CLIPS])


###############################################################################
# And how long each of them is on
###############################################################################
def scenes(live_db, is_short=False):
  """The moments that are on the screen, with 'ready': the seconds before the serve, 'shots':
  how many times the ball is hit, none when nobody plays, and 'lasts': all of it."""
  found = moments(live_db)
  chosen = clips(found) if is_short else range(len(found) - 1)
  gaps = [one['gap'] for one in found if one['gap']]
  usual = statistics.median(gaps) if gaps else 1
  shown = []
  for number in chosen:
    one, then = found[number], found[number + 1]
    if one['benches'] and not is_short:
      shown.append(still(dict(one, spots=one['benches']), SET_OVER))
      one = dict(one, says='')
    shots = min(SHOTS, max(2, round(1 + 2 * (one['gap'] or usual) / usual)))
    ready = WALK if one['is_new'] else READY
    after = SEEN + (HEARD if is_big(one) or then['is_new'] else 0)
    shown.append(dict(one, ready=ready, shots=shots, lasts=ready + SERVE + SHOT * shots + after))
    if is_short and number + 1 not in chosen and number + 2 < len(found):
      shown.append(still(then, STILL))
  return [*shown, still(found[-1], THE_END)]


def still(one, lasts):
  """Nobody plays: it is only for the score."""
  return dict(one, wins=None, ready=0, shots=0, lasts=lasts)


def film(live_db, is_short=False):
  """What site/tv-replay.ts plays: the moments, with a number of 'places' for each of 'spots',
  the seconds that all of it lasts and how much faster than in a match everything goes. parts:
  for the line under it, the sets, [(the number, its seconds, [(where in it something was
  decided, in percent, what)])]."""
  key = 'tv:film:%s:%s:%d:%d' % (config.CURRENT_VERSION_ID, live_db.ref, live_db.step, is_short)
  found = memcache.get(key)
  if found is None:
    shown, places, parts = scenes(live_db, is_short), [], []
    pace = max(1, sum(one['lasts'] for one in shown) / LENGTH)
    for one in shown:
      if not parts or parts[-1][0] != one['set'] + 1:
        parts.append((one['set'] + 1, 0, []))
      number, seconds, marks = parts[-1]
      if is_big(one):
        marks.append((seconds, one['big']['what']))
      parts[-1] = (number, seconds + one['lasts'] / pace, marks)
      spots = [place_of(*spot) for spot in one['spots']]
      places += [spot for spot in spots if spot not in places]
      one['spots'] = [places.index(spot) for spot in spots]
      one['lasts'], one['ready'] = round(one['lasts'] / pace, 2), round(one['ready'] / pace, 2)
    found = {
      'length': round(sum(one['lasts'] for one in shown), 2),
      'pace': round(pace, 3),
      'places': places,
      'moments': [{what: one[what] for what in one if what not in OURS} for one in shown],
      'parts': [
        (number, round(seconds, 2), [(round(100 * at / seconds, 2), what) for at, what in marks])
        for number, seconds, marks in parts
      ],
    }
    memcache.set(key, found, time=KEPT)
  return found


def place_of(x, y, what):
  """A spot for the script, which moves the ball in meters and the players in CSS."""
  left, top, meter = live_stage.place(x, y)
  move = 'translate(%.1fpx, %.1fpx) scale(%.3f)' % (left, top, meter * TALL / 100)
  return {'x': x, 'y': y, 'what': what, 'move': move, 'near': top > live_stage.HEIGHT / 2}


###############################################################################
# On the screen
###############################################################################
def address(live_db, is_short=False):
  """Where the screen finds it. Another one in every language, and when somebody has touched the
  match since, so the browser can keep it."""
  mark = '%d-%s' % (live_db.step, i18n.get_lang())
  return flask.url_for('tv_film', ref=live_db.ref, v=mark, short=1 if is_short else None)


def cup_of(shown, cup=''):
  """What the match was for: {'name', 'round', 'final'}, or None. It may be the final of a cup
  that nobody had thought of when it began. shown: live.show(). cup: of replays.Replay."""
  return shown['slam'] or ({'name': cup, 'round': _('Final'), 'final': True} if cup else None)


def shelf():
  """What there is to see again, under the set: the finals first. Not a word about who won."""
  found = []
  for one in replays.known()[:ON_THE_SHELF]:
    live_db = live_store.by_ref(one.ref)
    if live_db and replays.is_one(live_db):
      shown, minutes = live.show(live_db), max(1, round(film(live_db)['length'] / 60))
      found.append(dict(shown, one=one, slam=cup_of(shown, one.cup), minutes=minutes))
  return found


def can_see(live_db):
  """A demo knows its end from the start, and people bet on it: before that only whoever runs
  Tennis can."""
  if not replays.is_one(live_db):
    return False
  if not live_db.demo or live_store.runs_club(live.me_db()):
    return True
  return live_store.score_of(live_db, datetime.utcnow()).winner is not None


@app.route('/tv/replay/<ref>/film/')
def tv_film(ref):
  """The court with the two on it and all that happened there (tv/replay.html), for the scene
  that plays it."""
  live_db = live.get_live(ref)
  if not can_see(live_db):
    flask.abort(404)
  found, peak = film(live_db, bool(flask.request.args.get('short'))), live_store.crowd(live_db).peak
  first, last = (
    [(*(found['places'][n][what] for what in ('x', 'y', 'what')),) for n in one['spots']]
    for one in (found['moments'][0], found['moments'][-1])
  )
  # The ground is as it was in the middle of it, and nobody has won anything yet.
  half = live_score.replay(live_db.actions[: len(live_db.actions) // 2])
  winner = live_store.score_of(live_db).winner
  response = flask.make_response(
    flask.render_template(
      'tv/replay.html',
      film=found,
      show=dict(live.show(live_db), big=None, score=half),
      is_short=bool(flask.request.args.get('short')),
      stage=live_stage,
      spots=first,
      crown=live_stage.crown(last[winner]),
      # As many as there were at most. Who they were is for the members, on the page of the match.
      stand=[{'id': 'r%d' % n, 'number': n, 'db': None, 'fan': None} for n in range(peak)],
      umpire_db=live.umpire_of(live_db),
    )
  )
  response.headers['Cache-Control'] = 'private, max-age=3600'
  return response
