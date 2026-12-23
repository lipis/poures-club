"""Panta Rhei, /panta-rhei/: a member's own life running (panta_rhei.py), for
nobody else's eyes. Signed-in members only, and no Prospects."""

from datetime import datetime
import functools

import flask

import auth
import panta_rhei
import push

from main import app

app.jinja_env.globals['sees_panta_rhei'] = panta_rhei.can_see


def insiders_only(f):
  """Whoever is signed out goes to sign in; for a Prospect the page doesn't
  exist."""

  @functools.wraps(f)
  def decorated_function(*args, **kwargs):
    if not panta_rhei.can_see(auth.current_user_db()):
      flask.abort(404)
    return f(*args, **kwargs)

  return auth.login_required(decorated_function)


@app.route('/panta-rhei/', endpoint='panta_rhei')
@insiders_only
def panta_rhei_page():
  now = datetime.utcnow()
  me = auth.current_user_db()
  start = panta_rhei.born(me.birthday) if me.birthday else None
  return flask.render_template(
    'panta_rhei.html',
    html_class='panta-rhei',
    title='Τα πάντα ρει',
    me=me,
    start=panta_rhei.stamp(start) if start else None,
    rows=panta_rhei.reading(start, now) if start else [],
    coming=panta_rhei.milestones(me.birthday, now) if start else [],
    # The reminders are phone notifications: without a device on none comes.
    has_devices=push.has_devices(me),
    amount=panta_rhei.amount,
    to_local=panta_rhei.to_local,
  )
