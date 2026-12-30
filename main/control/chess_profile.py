"""The chess profile of a player (chess_profile.py).

/profile/chess/ changes their flag and nothing else: their own, or for an admin anybody's
(?of=<username>). Every tap is saved at once, and the top of the page is how they look on
the broadcast (macro/chess.html), so it changes while they look. Their name on chess.com and
the rest stay where they are, on /profile/."""

import flask
from google.appengine.ext import ndb

import auth
import chess_club
import chess_profile
import club_elo
import clubs
import flags
from i18n import gettext as _
import model

from main import app
from .team import TeamTapForm
from .team import tapped_or_400
from .tennis import nation

app.jinja_env.globals['chess_flag'] = chess_profile.flag_of
app.jinja_env.globals['chess_board'] = chess_club.board


@app.template_global('chess_material')
def material_bar(fen):
  """The bar next to a game that is still being played: what each of the two has on the
  board, which chess.com shows them too."""
  more = chess_club.material(fen)
  text = '%+d' % more if more else '='
  return {'white': chess_club.share(100 * more), 'text': text, 'title': _('Υλικό')}


def whose():
  """Whose chess profile it is to change: their own, or anybody's for an admin. Only of
  whoever is in the chess club."""
  user_db, username = auth.current_user_db(), flask.request.args.get('of')
  if username and user_db.admin:
    user_db = model.User.get_by('username', username)
  if not user_db or user_db.outsider or clubs.CHESS not in user_db.club_tags_keys():
    flask.abort(404)
  return user_db


@app.route('/profile/chess/')
@auth.login_required
def chess_edit():
  user_db = whose()
  is_me = user_db.key == auth.current_user_key()
  mine = chess_profile.flag_of(user_db)
  return flask.render_template(
    'player/chess_edit.html',
    title='Το σκακιστικό σου προφίλ' if is_me else user_db.name,
    user_db=user_db,
    is_me=is_me,
    of=None if is_me else user_db.username,
    elo=club_elo.of(user_db).get(clubs.CHESS),
    mine=mine,
    nation=nation(mine),
    first=[(key, nation(key)) for key in chess_profile.FIRST],
    world=[(flags.OURS, nation(flags.OURS)), *flags.WORLD],
    tap=TeamTapForm(),
  )


@app.route('/profile/chess/save/', methods=['POST'])
@auth.login_required
def chess_save():
  """One tap on a flag."""
  tapped_or_400()
  user_db, form = whose(), flask.request.form
  flag = chess_profile.clean_flag(form.get('value') or '')
  if form.get('name') != 'flag' or not flag:
    flask.abort(400)
  save_flag(user_db.key, flag)
  return flask.jsonify(saved=True)


@ndb.transactional()
def save_flag(user_key, flag):
  user_db = user_key.get(use_cache=False)
  user_db.chess_flag = flag
  user_db.put()
