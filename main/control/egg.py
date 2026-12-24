"""The easter eggs (eggs.py): where script/site/eggs.ts says that a member found
one, and the hidden page that opens at half of them."""

from datetime import date
from datetime import datetime

import flask

import auth
import clubs
import eggs
import i18n
import match_cache
import meetings
import model
import slam_store

from main import app
from .history import viewer

app.jinja_env.globals['eggs_on'] = lambda: eggs.is_on(viewer())
app.jinja_env.globals['eggs_opened'] = eggs.has_opened


@app.route(
  '/profile/egg/<any(%s):egg>/' % ', '.join('"%s"' % egg for egg in eggs.EGGS), methods=['POST']
)
@auth.login_required
def egg_found(egg):
  user_db = auth.current_user_db()
  if egg not in eggs.OPEN_TO_ALL and not eggs.is_on(user_db):
    flask.abort(404)
  reached = eggs.found(user_db.key, egg, slam_store.today())
  if not reached:
    return flask.jsonify({})
  # Half of them or the last one: the way into the hidden page.
  return flask.jsonify(
    {
      'url': flask.url_for('egg_page'),
      'text': i18n.gettext('Τα βρήκες όλα.' if reached == 'all' else 'Βρήκες τα μισά.'),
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
      opened=eggs.has_opened(me),
      place=next((i for i, (db, _) in enumerate(finders, 1) if db.key == me.key), None),
    )
  )
  response.headers['X-Robots-Tag'] = 'noindex, nofollow'
  return response


@app.route('/admin/eggs/')
@auth.admin_required
def admin_eggs():
  """All of them on one page: how to find each, what it does, who has."""
  found = {egg: [] for egg in eggs.EGGS}
  hunters = []
  for user_db in model.User.query().fetch():
    if not user_db.active or not eggs.count(user_db):
      continue
    hunters.append((user_db, eggs.count(user_db)))
    for egg, day in user_db.eggs.items():
      if egg in found:
        found[egg].append((user_db, date.fromisoformat(day)))
  for finds in found.values():
    finds.sort(key=lambda find: find[1])
  # The most first; of two with them all, whoever got there first.
  hunters.sort(key=lambda one: (-one[1], one[0].eggs_all or datetime.max, one[0].name or ''))
  now = datetime.utcnow()
  bagel_db = next((db for db in reversed(match_cache.matches()) if eggs.bagel(db)), None)
  return flask.render_template(
    'admin/admin_eggs.html',
    title='Easter eggs',
    html_class='admin-eggs',
    back_url_for='admin',
    eggs=eggs,
    found=found,
    hunters=hunters,
    bagel_url=flask.url_for('match_view', match_id=bagel_db.key.id()) if bagel_db else None,
    rabbit_out=eggs.rabbit_is_out(now),
    rabbit_at=meetings.to_local(meetings.slot_start(clubs.AGENTS, now)),
  )
