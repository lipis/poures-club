"""One-time data moves that run by themselves after a deploy (main.py), so
nothing needs a manual step."""

from datetime import datetime
import logging

from google.appengine.ext import ndb

import clubs
import model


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


OLD_K = 30
OFFICIAL_K = 32


def official_k(config_db):
  """Tennis moves from its old K factor of 30 to 32, the classic value of
  chess Elo that our chess and poker already use, and every match since
  2021 is rated again with it (Lipis, 2026-12-22, issue 237: "Recalculate
  everything (K 32)"). The order of the ranking stays as it was; nobody
  moves more than a few points.

  Once: a new install starts at 32 and has nothing to move, and a K factor
  saved in Admin > Config afterwards is left alone."""
  if config_db.k_official_done or config_db.k != OLD_K:
    return
  moved = _move_to_official_k()
  # This instance's copy follows, whoever made the move.
  fresh_db = model.Config.get_master_db()
  config_db.k = fresh_db.k
  config_db.k_official_done = fresh_db.k_official_done
  config_db.elo_recalculate_started = fresh_db.elo_recalculate_started
  if not moved:
    return
  import task

  task.recalculate_all()
  logging.info('Official K: tennis K %d -> %d, recalculation started', OLD_K, OFFICIAL_K)


@ndb.transactional
def _move_to_official_k():
  """True for the one instance that makes the move, so the recalculation
  starts once even when two instances wake up together."""
  config_db = ndb.Key(model.Config, 'master').get()
  if not config_db or config_db.k_official_done or config_db.k != OLD_K:
    return False
  config_db.k = OFFICIAL_K
  config_db.k_official_done = True
  config_db.elo_recalculate_started = datetime.utcnow()
  config_db.put()
  return True
