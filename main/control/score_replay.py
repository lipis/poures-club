"""The score of a Slam match again, point by point (Lipis, 2026-12-30: "add the replay to the
Slams only", for a match that was counted properly, "choosing the speed as well", "score only").

It is the scoreboard and nothing else, on the court of that Slam, in a box over the page that
somebody is on: the bracket, the match, or its broadcast. The Poures Finals are a Slam too. It
takes every point of the match (replays.py), and it doesn't matter who counted them. With the
court and the ball, and for any other match, a replay is on Poures TV (tv_replay.py).

All of it is worked out here, and the browser has only the clock (site/score-replay.ts). film() is
the board every time that the score stood still, and the seconds that it stays there: longer when
there is more to read, or when the next point can decide something. The key moments ("yes, do the
key moments", Lipis, the same day) are the break, set and match points, each with what came of it.
For those every board has seconds of its own, and none when it isn't one of them.

The results of a demo are only sets, so the points of its matches are made up (live_demo.py)."""

from datetime import datetime
from datetime import timedelta
import zlib

import flask
from google.appengine.ext import ndb

import former
from i18n import gettext as _
import live_demo
import live_score
import model
import replays
import slam_store
import slams
import teams

from . import live
from . import tv_replay

from main import app

# How many seconds the board stays as it is.
POINT = 1.2
BIG = 1.9  # the next point can win a game against the serve, a set or the match
GAME = 2.1  # one is over, and the umpire says who leads
SET = 3.2
CAME = 2.1  # at least, in the key moments: what came of one
END = 4


###############################################################################
# Which match has one
###############################################################################
def slam_of(live_db):
  """The Slam that it counts for: {'name', 'round', 'final', 'look', 'surface'}, or None. It is
  what the bracket says now, for a match can go in it, or out of it, after it was played."""
  if live_db.demo:
    text = live.slam_text(live_db)
    return dict(text, look=live_db.look, surface=live_db.surface) if text else None
  match_db = replays.saved(live_db)
  labels = slam_store.safely(slam_store.labels) or {}
  found = labels.get(match_db.key.id()) if match_db else None
  if not found:
    return None
  slam_db, label, blanks, _won_by = found
  return {
    'name': slam_db.name,
    'round': _(label, **blanks),
    'final': label == 'Final',
    'look': slam_store.look_of(slam_db, live_db.surface),
    'surface': live_db.surface,
  }


def address(live_db):
  """Where it is, or '' when there isn't one, or not for whoever asks."""
  if not live_db or not tv_replay.can_see(live_db) or not slam_of(live_db):
    return ''
  return flask.url_for('score_again', ref=live_db.ref)


def of_match(match_db):
  """The same for a match that is saved."""
  return address(match_db.live_key.get()) if match_db.live_key else ''


def of_slam(slam_db, rounds, by_id):
  """{the key of a place: where the replay of its match is}, for the whole bracket. by_id: the
  matches (slam_store.matches_by_id()). A place that took two matches has that of the last one."""
  done = [slot for slot in slams.all_slots(rounds) if slot['state'] == slams.DONE]
  if slam_db.demo:
    return {
      slot['key']: flask.url_for('pretend_replay', ref=slam_db.ref, key=slot['key'])
      for slot in done
    }

  keys = {
    match_id: by_id[match_id].live_key
    for slot in done
    for match_id in slot['match_ids']
    if match_id in by_id
  }
  live_dbs = ndb.get_multi([key for key in keys.values() if key])
  refs = {one.key: one.ref for one in live_dbs if one and replays.is_one(one)}
  return {
    slot['key']: flask.url_for('score_again', ref=refs[keys[match_id]])
    for slot in done
    for match_id in slot['match_ids']
    if keys.get(match_id) in refs
  }


###############################################################################
# What the browser plays
###############################################################################
def film(live_db, is_final=False):
  """{'moments': the board, every time that the score stood still, 'parts': the line under it, as
  that of the TV (tv_replay.film()), but as long as there are points, 'winner': 0, 1 or None, for
  they may have stopped in the middle, 'final': whether it was one}."""
  found, moments, parts, before = tv_replay.moments(live_db), [], [], None
  is_timed = found[-1]['played'] > 0
  for one in found:
    is_last = one is found[-1]
    # What came of a key moment comes right after it.
    came = bool(before) and tv_replay.is_big(before)
    lasts = seconds_of(one, is_last)
    moments.append(
      {
        **{what: one[what] for what in ('sets', 'ties', 'won', 'points', 'serves', 'says')},
        'tag': tag_of(one, is_final),
        'big': one['big']['side'] if one['big'] else None,
        'took': before['wins'] if before else None,
        'clock': '%d:%02d' % divmod(one['played'] // 60, 60) if is_timed else '',
        'lasts': lasts,
        'key': max(lasts, CAME) if came or is_last else lasts if tv_replay.is_big(one) else 0,
      }
    )
    if not parts or parts[-1][0] != one['set'] + 1:
      parts.append((one['set'] + 1, len(moments) - 1, []))
    if tv_replay.is_big(one):
      parts[-1][2].append((len(moments) - 1, one['big']['what']))
    before = one
  return {
    'moments': moments,
    'parts': shares(parts, len(moments) - 1),
    'winner': live_score.replay(live_db.actions).winner,
    'final': is_final,
  }


def seconds_of(one, is_last):
  if is_last:
    return END
  if one['benches']:
    return SET
  return max(GAME if one['is_new'] else POINT, BIG if tv_replay.is_big(one) else 0)


def tag_of(one, is_final=False):
  """[what the next point is worth or what has just happened, the look of it], or None."""
  if one['big']:
    # Nobody may have known that it counts for a final when they played it.
    is_title = is_final and one['big']['what'] == 'match'
    text = one['big']['text']
    return [text.replace('MATCH', 'CHAMPIONSHIP') if is_title else text, one['big']['what']]
  if one['over']:
    return [one['tag'], 'over']
  if one['tag']:
    return [one['tag'], 'tiebreak']
  # 'DEUCE 3' looks like any other deuce.
  return [one['news'], one['news'].split()[0].lower()] if one['news'] else None


def shares(parts, last):
  """[(the number of a set, how many points it has, [(where in it something could be decided, in
  percent, what)])], out of [(its number, its first moment, [(a moment, what)])]."""
  ends = [first for _number, first, _marks in parts[1:]] + [last]
  return [
    (
      number,
      end - first,
      [(round(100 * (at - first) / (end - first), 2), what) for at, what in marks],
    )
    for (number, first, marks), end in zip(parts, ends)
    if end > first
  ]


###############################################################################
# On the screen
###############################################################################
def box(live_db, on_tv=''):
  """The box with the scoreboard in it (live/score_replay.html). on_tv: where the same match is
  on Poures TV, with its court."""
  dbs, slam = former.members(live_db.player_keys), slam_of(live_db)
  return live.no_store(
    flask.render_template(
      'live/score_replay.html',
      film=film(live_db, slam['final']),
      slam=slam,
      sign=live.sign(slam['name']),
      sides=[
        {'name': db.nickname, 'flag': teams.flag_of(db), 'photo': db.avatar_url_size(160)}
        for db in dbs
      ],
      umpire_db=live.umpire_of(live_db),
      umpire=live_db.umpire,
      on_tv=on_tv,
    )
  )


@app.route('/live/<ref>/replay/')
def score_again(ref):
  """For the script that opens it over the page (site/score-replay.ts)."""
  live_db = live.get_live(ref)
  if not address(live_db):
    flask.abort(404)
  return box(live_db, flask.url_for('tv_again', ref=live_db.ref))


###############################################################################
# In a demo
###############################################################################
def pretend(slam_db, rounds, slot):
  """A match with the last result of a place, and points that nobody has played."""
  one, other, *sets = slam_db.results[slot['key']][slot['counted'][-1]][:4]
  look, (label, blanks) = slam_store.look_of(slam_db), slams.round_label(rounds, slot['round'])
  seed = zlib.crc32(('%s %s' % (slam_db.ref, slot['key'])).encode())
  return model.LiveMatch(
    demo=True,
    player1_key=ndb.Key(model.User, one),
    player2_key=ndb.Key(model.User, other),
    surface=live_demo.COURTS[look],
    slam={
      'name': slam_db.name,
      'round': [label, blanks],
      'final': label == 'Final',
      'look': look,
    },
    actions=live_demo.match_of(sets, datetime.utcnow() - timedelta(hours=2), seed),
  )


@app.route('/slam/<ref>/replay/<key>/')
def pretend_replay(ref, key):
  """The same for a place of a demo's bracket. Whoever has its link sees all of the demo."""
  slam_db = slam_store.by_ref(ref)
  if not slam_db or not slam_db.demo or not slam_db.draw_done:
    flask.abort(404)
  rounds = slam_store.bracket(slam_db)
  slot = next((one for one in slams.all_slots(rounds) if one['key'] == key), None)
  if not slot or slot['state'] != slams.DONE:
    flask.abort(404)
  return box(pretend(slam_db, rounds, slot))
