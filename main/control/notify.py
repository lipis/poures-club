"""Phone notifications (push.py): the bell in the header and the switch on
/profile/ save or delete this device's subscription. Turning them on sends a first one right away."""

import flask

import auth
import family_phones
import i18n
import iphone
import push

from main import app


def push_bell_key():
  """For the bell in the header: the key a browser needs to turn the
  notifications on, for the active members and the teams. Never breaks a page."""
  try:
    user_db = auth.account_db()
    return push.public_key() if user_db and user_db.active else ''
  except Exception:
    app.logger.exception('push.bell failed')
    return ''


def push_hears():
  """What whoever is looking would hear about, or '' for those with no bell."""
  return push.hears(auth.account_db()) if push_bell_key() else ''


def push_denied(in_app=False):
  """Where they open again, for whoever has said no to them on this device. in_app: in the app
  of an iPhone or an iPad."""
  if in_app or iphone.browser_of(flask.request.user_agent.string):
    return i18n.gettext('Ανοίγουν όποτε θες από τις Ρυθμίσεις: Γνωστοποιήσεις › Poures.')
  return i18n.gettext('Είναι κλειστές για το site στις ρυθμίσεις του browser. Άνοιξέ τες από εκεί.')


app.jinja_env.globals.update(
  push_bell_key=push_bell_key, push_hears=push_hears, push_denied=push_denied
)


@app.route('/app/push/', methods=['POST'])
@auth.account_required
def push_subscription():
  """{"on": true, "subscription": {...}, "quiet": bool} or {"on": false, "endpoint": "..."}."""
  data = flask.request.get_json(silent=True) or {}
  user_db = auth.account_db()
  quiet = data.get('quiet')  # a visit re-saves a device that's on, quietly
  # One that they turned on only for something else isn't on here.
  if data.get('on') and quiet and family_phones.only_here(user_db, data.get('subscription')):
    return flask.jsonify({'on': False})
  if data.get('on'):
    if not push.subscribe(user_db, data.get('subscription')):
      flask.abort(400)
    if not quiet:
      push.test(user_db)
  else:
    push.unsubscribe(user_db, data.get('endpoint'))
  # keeps: the browser holds on to the device, it still rings for the other thing.
  keeps = family_phones.rings(data.get('endpoint'))
  return flask.jsonify(
    {'on': bool(data.get('on')), 'keeps': keeps, 'devices': push.has_devices(user_db)}
  )
