"""One-time data moves that run by themselves after a deploy (main.py), so
nothing needs a manual step."""

from datetime import datetime
import logging

from google.appengine.ext import deferred
from google.appengine.ext import ndb

import chess_club
import clubs
import model
import secret_pages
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


# Goes up when util.phone_filter learns to read more: the saved ones go through it again.
PHONES = 2


def phones(config_db):
  """The phones saved before every one was written the same way
  (util.phone_filter). What isn't a phone stays as it is: the members' list has
  them under "Phone to fix"."""
  if (config_db.phones_edition or 0) >= PHONES:
    return
  changed = [
    db
    for kind in (model.User, model.FamilyPerson)
    for db in kind.query()
    if util.phone_filter(db.phone) != db.phone
  ]
  if changed:
    ndb.put_multi(changed)
  config_db.phones_edition = PHONES
  config_db.put()
  logging.info('Phones written the same way: %d updated', len(changed))


def band_page(config_db):
  """The page of a band (band.py) got its file before a page could be given to a member.
  It goes to the one with the name in there, if there is one."""
  if config_db.band_given:
    return
  file_db = model.RunLog.get_by_id('band')
  secret_pages.give('band', (file_db and file_db.data or {}).get('name', ''))
  config_db.band_given = True
  config_db.put()


# The personal pages (secret_pages.py) whose member told us in person that everybody may see
# theirs.
SAID_YES = ('champ',)


def said_yes(config_db):
  """Makes these pages public, each only once: after that it's up to their member again, and
  the switch on the page is still theirs."""
  keys = [key for key in SAID_YES if key not in config_db.said_yes]
  if not keys:
    return
  for key in keys:
    page_db = model.SecretPage.get_by_id(key) or model.SecretPage(id=key)
    # An empty site, or one of another club, has nobody who said so.
    if model.User.get_by('username', secret_pages.member_of(key)) and not page_db.open:
      page_db.populate(open=True, opened=datetime.utcnow())
      page_db.put()
  config_db.said_yes += keys
  config_db.put()


def chess_flags(config_db):
  """Whoever was in the chess club before it had flags of its own gets the one of their
  chess.com account. That is a question to chess.com for each of them, so it goes on by
  itself after the request."""
  if config_db.chess_flags_done:
    return
  if no_chess_flag():
    deferred.defer(ask_chess_flags)
  config_db.chess_flags_done = True
  config_db.put()


def no_chess_flag():
  found = model.User.query(model.User.clubs == clubs.CHESS)
  return [user_db for user_db in found if user_db.chess and not user_db.chess_flag]


def ask_chess_flags():
  """When chess.com doesn't answer for somebody, the queue does it again later for whoever is
  left."""
  waiting = []
  for user_db in no_chess_flag():
    account = chess_club.lookup(user_db.chess)
    if account and account.flag is None:
      waiting.append(user_db.chess)
    elif account and account.flag:
      give_chess_flag(user_db.key, account.flag)
  if waiting:
    raise ConnectionError('chess.com says nothing about %s' % ', '.join(waiting))


@ndb.transactional()
def give_chess_flag(user_key, flag):
  """Whoever has picked one in the meantime keeps it."""
  user_db = user_key.get(use_cache=False)
  if user_db and not user_db.chess_flag:
    user_db.chess_flag = flag
    user_db.put()
