"""The pages' side of the rally (rally.py): the one of whoever is looking, the stop they
get to, and how far everybody is for the admins."""

import flask

import auth
import eggs
import match_cache
import model
import rally
import slam_store

from main import app


def rally_of(user_db, player_dbs=None):
  """The rally of a member, or None if there is none for them. player_dbs: User.players(),
  from a page that has them already."""
  if not user_db or not user_db.active or not user_db.is_player or not eggs.is_on(user_db):
    return None
  player_dbs = model.User.players() if player_dbs is None else player_dbs
  return rally.Rally(
    user_db.key,
    match_cache.player_matches(user_db.key)[::-1],
    {player_db.key for player_db in player_dbs if player_db.active},
    rally_days(user_db),
    slam_store.today(),
  )


def rally_days(user_db):
  return {int(stop): day for stop, day in eggs.days_of(user_db, rally.KIND).items()}


@app.route('/profile/rally/<int:stop>/', methods=['POST'])
@auth.login_required
def rally_stop(stop):
  user_db = auth.current_user_db()
  mine = rally_of(user_db)
  if not mine or not mine.waits(stop):
    flask.abort(404)
  eggs.note(user_db.key, '%s%d' % (rally.KIND, stop), slam_store.today())
  return flask.jsonify({})


def rally_board(user_dbs):
  """[(member, {stop: the day}, the days it took them)] of those who have started, the
  furthest first and then whoever got there first."""
  player_dbs = model.User.players()
  rows = []
  for user_db in user_dbs:
    days = rally_days(user_db)
    if days:
      mine = rally_of(user_db, player_dbs)
      rows.append((user_db, days, mine.took if mine else None))
  return sorted(rows, key=lambda row: (-len(row[1]), max(row[1].values()), row[0].name or ''))
