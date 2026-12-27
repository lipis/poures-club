import importlib

import flask

import auth
import config
import h2h_stats
import i18n
import match_cache
import model
import teams
import util

from main import app
from .rally import rally_of


def h2h_record(player1_db, player2_db):
  """Matches between two players (newest first) and the sets each one won."""
  pair = {player1_db.key, player2_db.key}
  match_dbs = [
    match_db
    for match_db in match_cache.player_matches(player1_db.key)
    if {match_db.player1_key, match_db.player2_key} == pair
  ]
  player1_wins = 0
  player2_wins = 0
  for match_db in match_dbs:
    if match_db.player1_key == player1_db.key:
      player1_wins += match_db.player1_sets
      player2_wins += match_db.player2_sets
    else:
      player1_wins += match_db.player2_sets
      player2_wins += match_db.player1_sets
  return match_dbs, player1_wins, player2_wins


def h2h_share_title(player1_db, player2_db, wins1, wins2):
  brand = config.BRAND_NAME
  if wins1 + wins2 == 0:
    return '%s vs %s | %s' % (player1_db.nickname, player2_db.nickname, brand)
  return '%s %d-%d %s | %s' % (player1_db.nickname, wins1, wins2, player2_db.nickname, brand)


def h2h_description(player1_db, player2_db, match_dbs, wins1, wins2, player1_probability):
  _ = i18n.gettext
  name1, name2 = player1_db.nickname, player2_db.nickname
  if match_dbs:
    text = _(
      '{a} εναντίον {b} στο {brand}: {w1}-{w2} σε σετ, σε {matches}. Τελευταίος αγώνας: {date}.',
      a=player1_db.name,
      b=player2_db.name,
      brand=config.BRAND_NAME,
      w1=wins1,
      w2=wins2,
      matches=_('1 αγώνα') if len(match_dbs) == 1 else _('{n} αγώνες', n=len(match_dbs)),
      date=i18n.format_date(max(m.date for m in match_dbs)),
    )
  else:
    text = _(
      '{a} εναντίον {b} στο {brand}: δεν έχουν παίξει ακόμα μεταξύ τους.',
      a=player1_db.name,
      b=player2_db.name,
      brand=config.BRAND_NAME,
    )
  text += ' ' + _(
    'Επόμενο σετ: {a} {p1}%, {b} {p2}%.',
    a=name1,
    b=name2,
    p1=int(round(player1_probability)),
    p2=100 - int(round(player1_probability)),
  )
  return text


###############################################################################
# Profile View
###############################################################################
@app.route('/<username1>/<username2>/')
def h2h(username1, username2):
  player1_db = model.User.get_by('username', username1)
  if not player1_db or player1_db.elo == 0:
    flask.abort(404)
  player2_db = model.User.get_by('username', username2)
  if not player2_db or player2_db.elo == 0:
    flask.abort(404)

  match_dbs, player1_wins, player2_wins = h2h_record(player1_db, player2_db)

  rows = []
  for match_db in sorted(match_dbs, key=lambda m: (m.date, m.created)):
    if match_db.player1_key == player1_db.key:
      rows.append(
        (
          match_db.date,
          match_db.player1_sets,
          match_db.player2_sets,
          match_db.elo1,
          match_db.elo2,
          match_db.elo1_diff,
          match_db.surface,
        )
      )
    else:
      rows.append(
        (
          match_db.date,
          match_db.player2_sets,
          match_db.player1_sets,
          match_db.elo2,
          match_db.elo1,
          match_db.elo2_diff,
          match_db.surface,
        )
      )
  stats = h2h_stats.h2h_stats(rows)

  player_dbs = model.User.by_rank()
  pick_dbs = [p for p in player_dbs if p.elo > 0]
  me_db = auth.current_user_db() if auth.is_logged_in() else None
  mine = me_db and me_db.key in (player1_db.key, player2_db.key)

  player2_probability = util.elo_probability(player1_db.elo, player2_db.elo) * 100

  player1_elo_wins, _ = util.elo_diff(player1_db.elo, player2_db.elo, 1)
  _, player2_elo_wins = util.elo_diff(player1_db.elo, player2_db.elo, 0)

  return flask.render_template(
    'h2h/h2h.html',
    title='%s vs %s' % (player1_db.nickname, player2_db.nickname),
    html_class='h2h',
    share_title=h2h_share_title(player1_db, player2_db, player1_wins, player2_wins),
    description=h2h_description(
      player1_db,
      player2_db,
      match_dbs,
      player1_wins,
      player2_wins,
      player1_probability=100 - player2_probability,
    ),
    og_image=flask.url_for(
      'og_h2h',
      username1=username1,
      username2=username2,
      v='%d-%s'
      % (
        len(match_dbs),
        importlib.import_module('control.player').share_version(player1_db, player2_db),
      ),
    ),
    og_image_alt=i18n.gettext(
      '{a} και {b} πρόσωπο με πρόσωπο: σετ και πιθανότητες για το επόμενο σετ.',
      a=player1_db.nickname,
      b=player2_db.nickname,
    ),
    player1_db=player1_db,
    player2_db=player2_db,
    boxes=[teams.box(player1_db), teams.box(player2_db)],
    never_met=(player1_wins + player2_wins == 0),
    match_dbs=match_dbs,
    stats=stats,
    pick_dbs=pick_dbs,
    rally=rally_of(me_db, player_dbs) if mine else None,
    cmp=lambda a, b: 1 if a > b else (2 if b > a else 0),
    player1_wins=player1_wins,
    player2_wins=player2_wins,
    player2_probability=player2_probability,
    player1_probability=(100 - player2_probability),
    player1_elo_wins=player1_elo_wins,
    player2_elo_wins=player2_elo_wins,
    elo_diff=player2_db.elo - player1_db.elo,
  )


@app.route('/h2h/')
def h2h_pick():
  """Head-to-head picker: /h2h/?p1=<username>&p2=<username>. With none
  given, the signed-in player against the player ranked next to them,
  else No. 1 against No. 2."""
  p1 = util.param('p1') or ''
  p2 = util.param('p2') or ''
  if not (p1 and p2):
    ranked = [p for p in model.User.by_rank() if p.elo > 0]
    me_db = auth.current_user_db()
    keys = [p.key for p in ranked]
    if me_db and me_db.key in keys and len(ranked) > 1:
      i = keys.index(me_db.key)
      p1, p2 = me_db.username, ranked[i - 1 if i else 1].username
    elif len(ranked) > 1:
      p1, p2 = ranked[0].username, ranked[1].username
    else:
      return flask.redirect(flask.url_for('welcome'))
  if p1 == p2:
    return flask.redirect(flask.url_for('player_profile', username=p1))
  return flask.redirect(flask.url_for('h2h', username1=p1, username2=p2))
