"""One-time data moves that run by themselves after a deploy (main.py), so
nothing needs a manual step."""

import logging

from google.appengine.ext import ndb

import clubs
import model
import util


def tennis_from_player(config_db):
  """The 'player' permission is gone: the Tennis club is the ranking now.
  Players move into Tennis; members who had only ticked Tennis ("wants to
  play") leave it, so nobody lands on the ranking by surprise. Tennis owners
  stay in Tennis."""
  if config_db.tennis_from_player_done:
    return
  changed = []
  for user_db in model.User.query():
    was_player = 'player' in user_db.permissions
    keys = [c for c in user_db.clubs if c != clubs.TENNIS]
    if was_player:
      keys.append(clubs.TENNIS)
    new_clubs = clubs.clean(keys, owns=user_db.owns)
    new_permissions = [p for p in user_db.permissions if p != 'player']
    if new_clubs != list(user_db.clubs) or new_permissions != list(user_db.permissions):
      user_db.clubs = new_clubs
      user_db.permissions = new_permissions
      changed.append(user_db)
  if changed:
    ndb.put_multi(changed)
  config_db.tennis_from_player_done = True
  config_db.put()
  logging.info('Tennis club from player: %d members updated', len(changed))


def phones(config_db):
  """The phones saved before every one was written the same way
  (util.phone_filter). What isn't a phone stays as it is."""
  if config_db.phones_done:
    return
  changed = [
    user_db for user_db in model.User.query() if util.phone_filter(user_db.phone) != user_db.phone
  ]
  if changed:
    ndb.put_multi(changed)
  config_db.phones_done = True
  config_db.put()
  logging.info('Phones written the same way: %d members updated', len(changed))
