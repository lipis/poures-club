"""The login that goes along to the app of an iPhone (/app/, iphone.py).

Safari keeps its cookies to itself: the app opens from the Home Screen with nobody in it, and
Google doesn't know them in there either, so it would ask for their address and password all
over again. But the address that the app starts with is ours to say, in the manifest of the
page that they add. So for whoever is in on /app/ that address has a key in it, and the app
opens with them in it.

An icon keeps its first address for as long as it is there, and so the key opens once, within
a day, and is no good after that."""

from datetime import UTC
from datetime import datetime

import flask
import itsdangerous

import model

PARAM = 'in'
DAY = 24 * 3600


def _signer():
  return itsdangerous.URLSafeTimedSerializer(flask.current_app.secret_key, salt='app-key')


def make(user_db):
  return _signer().dumps(user_db.key.id())


def spend(key):
  """Whose key it is, or None for one that doesn't open. It doesn't open again, and neither
  does any other that was made for them before."""
  try:
    user_id, made = _signer().loads(key, max_age=DAY, return_timestamp=True)
  except itsdangerous.BadData:
    return None
  user_db = model.User.get_by_id(user_id) if isinstance(user_id, int) else None
  made = made.astimezone(UTC).replace(tzinfo=None)
  if not user_db or (user_db.app_key_spent and made <= user_db.app_key_spent):
    return None
  user_db.app_key_spent = datetime.utcnow()
  user_db.put()
  return user_db
