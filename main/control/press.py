"""The press conference on the page of a match (press.py): what its two forms send."""

import flask

import auth
import model
import press

from main import app
from .google_photos import PickForm
from .match import stake_of

app.jinja_env.globals.update(press=press, stake_of=stake_of)


def match_or_404(match_id):
  if not PickForm().validate_on_submit():
    flask.abort(400)
  match_db = model.Match.get_by_id(match_id)
  if not match_db:
    flask.abort(404)
  return match_db


@app.route('/match/<int:match_id>/press/', methods=['POST'])
@auth.login_required
def match_press(match_id):
  match_db = match_or_404(match_id)
  answer = flask.request.form.get('answer', '')
  if not press.save(match_db, auth.current_user_key(), answer, stake_of(match_db)):
    flask.abort(404)
  return flask.redirect(flask.url_for('match_view', match_id=match_id))


@app.route('/match/<int:match_id>/press/<int:user_id>/delete/', methods=['POST'])
@auth.admin_required
def match_press_delete(match_id, user_id):
  for quote_db in press.of(match_or_404(match_id)):
    if quote_db.user_key.id() == user_id:
      quote_db.key.delete()
  return flask.redirect(flask.url_for('match_view', match_id=match_id))
