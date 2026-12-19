# coding: utf-8
"""Phone notifications (push.py): the switch on /profile/ saves or deletes
this device's subscription. Turning them on sends a first one right away."""

import flask

import auth
import push

from main import app


@app.route('/app/push/', methods=['POST'])
@auth.login_required
def push_subscription():
  """{"on": true, "subscription": {...}, "quiet": bool} or {"on": false, "endpoint": "..."}."""
  data = flask.request.get_json(silent=True) or {}
  user_db = auth.current_user_db()
  if data.get('on'):
    if not push.subscribe(user_db, data.get('subscription')):
      flask.abort(400)
    if not data.get('quiet'):  # the profile page re-saves a device that's on, quietly
      push.test(user_db)
  else:
    push.unsubscribe(user_db, data.get('endpoint'))
  return flask.jsonify({'on': bool(data.get('on')), 'devices': push.has_devices(user_db)})
