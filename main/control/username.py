"""What the site says about a username while somebody types it (macro/forms.html,
site/username.ts): the address that comes out of it, and what is wrong with it."""

import flask

import auth
import i18n
import model
import util

from main import app
from .athlete_details import may_edit


@app.route('/profile/username/')
@auth.account_required
def username_check():
  """user: the id of whoever it is for, in a form about somebody else, or 0 for somebody new,
  when an admin types it. l: the language of that page."""
  me, user_id = auth.account_db(), flask.request.args.get('user', type=int)
  user_key = me.key
  if me.admin and user_id == 0:
    user_key = None
  elif user_id:
    user_db = model.User.get_by_id(user_id)
    if user_db and (me.admin or may_edit(me, user_db)):
      user_key = user_db.key
  name = util.strip_filter(flask.request.args.get('name'))
  problem = model.User.name_problem(name, user_key) if name else None
  with i18n.speaking(flask.request.args.get('l') or i18n.get_lang()):
    response = flask.jsonify(
      link=model.User.link_of(name), problem=i18n.gettext(problem) if problem else ''
    )
  response.headers['Cache-Control'] = 'private, no-store'
  return response
