"""The sofa of the lobby (control/lobby.py), where whoever is new hangs out with the others until
a club lets them in.

1. Nobody is on it by themselves. Whoever has just come is a potato without a name, and one tap
   sits them down: then the ones with an account see their name and their photo, also whoever is
   new. That tap is what says yes to it, and another one takes it back. A visitor hears only how
   many they are.
2. They stay on it for KEPT, because we are few and not all there at the same hour. Who is there
   right now has a light (audience.py).
3. Anybody in the crew can sit down with them for a while. Whoever was new and got into a club has
   left the sofa for it."""

import collections
from datetime import datetime
from datetime import timedelta

from google.appengine.ext import ndb

import audience
import model

HERE = 'lobby'  # its name in audience.py
KEPT = timedelta(days=7)
MOST = 60  # on it at once

# One of those who sit. is_here: they have the lobby open now.
Seat = collections.namedtuple('Seat', 'user_db is_here')

# seats: the ones that this viewer may see. count: how many sit. sits: whether the viewer does.
Sofa = collections.namedtuple('Sofa', 'seats count sits')


def _key():
  return ndb.Key(model.Lobby, model.Lobby.ONE)


def _kept(sits, now):
  return {who: one for who, one in sits.items() if now - datetime.fromisoformat(one['at']) <= KEPT}


def _change(change, now):
  @ndb.transactional()
  def run():
    lobby_db = _key().get() or model.Lobby(key=_key())
    sits = _kept(lobby_db.sits, now)
    change(sits)
    if sits != lobby_db.sits:
      lobby_db.sits = sits
      lobby_db.put()

  run()


def can_sit(user_db):
  return bool(user_db and user_db.active and not user_db.outsider)


def sit(user_db, now):
  def change(sits):
    who = str(user_db.key.id())
    if who in sits or len(sits) < MOST:
      sits[who] = {'at': now.isoformat(), 'new': user_db.in_lobby}

  if can_sit(user_db):
    _change(change, now)


def stand(user_db, now):
  _change(lambda sits: sits.pop(str(user_db.key.id()), None), now)


def is_here(user_db):
  """Their page says so each time that it asks for its news."""
  if can_sit(user_db):
    audience.here(HERE, audience.who_asks(user_db))


def seats(now):
  """Everybody who sits: the ones who are there now first, and then the last to come."""
  lobby_db = _key().get()
  sits = _kept(lobby_db.sits, now) if lobby_db else {}
  ids = sorted(sits, key=lambda who: sits[who]['at'], reverse=True)
  user_dbs = ndb.get_multi([ndb.Key(model.User, int(who)) for who in ids])
  here = audience.here(HERE) if ids else ()
  found = [
    Seat(user_db, 'u' + who in here)
    for who, user_db in zip(ids, user_dbs, strict=True)
    if can_sit(user_db) and user_db.in_lobby == sits[who]['new']
  ]
  return sorted(found, key=lambda seat: not seat.is_here)


def seen_by(viewer_db, now):
  """The Sofa for whoever looks."""
  found = seats(now)
  sits = bool(viewer_db) and any(seat.user_db.key == viewer_db.key for seat in found)
  return Sofa(found if can_sit(viewer_db) else [], len(found), sits)
