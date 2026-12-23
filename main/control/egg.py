"""The easter eggs (eggs.py): where script/site/eggs.ts says that a member found
one, and the hidden page of those who found them all."""

from datetime import date

import flask

import auth
import eggs
import i18n
import model
import slam_store

from main import app
from .history import viewer

app.jinja_env.globals['eggs_on'] = lambda: eggs.is_on(viewer())


@app.route(
  '/profile/egg/<any(%s):egg>/' % ', '.join('"%s"' % egg for egg in eggs.EGGS), methods=['POST']
)
@auth.login_required
def egg_found(egg):
  user_db = auth.current_user_db()
  if egg not in eggs.OPEN_TO_ALL and not eggs.is_on(user_db):
    flask.abort(404)
  if not eggs.found(user_db.key, egg, slam_store.today()):
    return flask.jsonify({})
  # The last one: the way into the hidden page.
  return flask.jsonify(
    {
      'url': flask.url_for('egg_page'),
      'text': i18n.gettext('Τα βρήκες όλα.'),
      'button': i18n.gettext('Έλα μέσα'),
    }
  )


@app.route('/potato/')
def egg_page():
  """Nobody hears of it: for the rest there is no such page."""
  me = viewer()
  if not eggs.can_open(me):
    flask.abort(404)
  finders = [
    (user_db, slam_store.to_local(user_db.eggs_all).date())
    for user_db in eggs.finders(model.User.query().fetch())
  ]
  days = {egg: date.fromisoformat(day) for egg, day in (me.eggs or {}).items() if egg in eggs.EGGS}
  response = flask.make_response(
    flask.render_template(
      'potato.html',
      html_class='history-page',
      title='Easter eggs',
      eggs=eggs.EGGS,
      days=days,
      finders=finders,
      place=next((i for i, (db, _) in enumerate(finders, 1) if db.key == me.key), None),
    )
  )
  response.headers['X-Robots-Tag'] = 'noindex, nofollow'
  return response
