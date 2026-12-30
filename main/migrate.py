"""One-time data moves that run by themselves after a deploy (main.py), so
nothing needs a manual step."""

from datetime import datetime
import logging

from google.appengine.ext import deferred
from google.appengine.ext import ndb

import chess_club
import clubs
import model
import own_pages
import secret_pages
import support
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


class RuleChange(ndb.Model):
  """An idea for a rule of the club, from when the rules page had a box for them."""

  user_key = ndb.KeyProperty()
  text = ndb.TextProperty()
  votes = ndb.JsonProperty(default={})  # {member id: 1 or -1}
  comments = ndb.JsonProperty(default=[])  # [{'user': member id, 'text'}]
  status = ndb.StringProperty()
  created = ndb.DateTimeProperty()


def rule_ideas(config_db):
  """The rules page had ideas for changes, with votes and comments. There is the support for
  them now (support.py), so each one that was still open goes there, as something that its
  author has asked, with what the others said of it. The rest had their answer."""
  if config_db.rule_ideas_done:
    return
  keys = [db.key for db in sorted(RuleChange.query(), key=lambda db: db.created)]
  is_done = True
  for idea_db in filter(None, map(_take_idea, keys)):
    try:
      _to_the_support(idea_db)
    except Exception:
      # Back where it was, for the next start: nothing that somebody wrote gets lost.
      logging.exception('Idea for the rules %s', idea_db.key.id())
      idea_db.put()
      is_done = False
  if is_done:
    config_db.rule_ideas_done = True
    config_db.put()
  logging.info('Ideas for the rules: %d', len(keys))


def _to_the_support(idea_db):
  user_db = idea_db.user_key.get()
  if user_db and idea_db.status == 'open':
    votes = list(idea_db.votes.values())
    said = [{'by': one['user'], 'text': one['text']} for one in idea_db.comments]
    support.put_new(
      user_db,
      idea_db.created,
      {'text': idea_db.text},
      {'event': 'votes', 'yes': votes.count(1), 'no': votes.count(-1), 'said': said},
      about=clubs.POKER,
      lang=user_db.lang,
    )


@ndb.transactional()
def _take_idea(idea_key):
  """None when another server, which started at the same time, has moved it already."""
  idea_db = idea_key.get(use_cache=False)
  if idea_db:
    idea_key.delete()
  return idea_db


def support_job(config_db):
  """The support looks for somebody from the first day (support.py). After that whether it does
  is up to whoever hires (hiring.py)."""
  if config_db.support_job_done:
    return
  if support.KEY not in config_db.jobs:
    config_db.jobs = [*config_db.jobs, support.KEY]
  config_db.support_job_done = True
  config_db.put()


def one_username(config_db):
  """Members had a nickname, which everybody saw, and a username of its own for the address of
  their page. Now they have one username, what everybody saw, and the address is made from it
  (User.rename). If two make the same address, the one who has it already keeps it, or else
  whoever came first, and the other gets a number. The old addresses are gone."""
  if config_db.one_username_done:
    return
  import main  # the addresses of the site's own pages are nobody's

  # A closed account that was merged into another one is not somebody, and has no page.
  user_dbs = [db for db in model.User.query() if not (db.username or '').startswith('_')]
  called = lambda user_db: user_db.nickname or user_db.name or ''
  fits = lambda user_db: user_db.username == model.User.link_of(called(user_db))
  # What the code calls somebody stays theirs, whoever else would like it.
  known = {db.known_as: db for db in user_dbs if db.known_as in own_pages.NAMES}
  taken, changed = set(), []
  with main.app.app_context():
    for user_db in sorted(user_dbs, key=lambda db: (not fits(db), db.created or datetime.max)):
      others = {name for name, known_db in known.items() if known_db.key != user_db.key}
      before = user_db.nickname, user_db.username
      user_db.rename(model.User.free_name(called(user_db), taken | others))
      taken.add(user_db.username)
      if (user_db.nickname, user_db.username) != before:
        changed.append(user_db)
  if changed:
    ndb.put_multi(changed)
  config_db.one_username_done = True
  config_db.put()
  logging.info('One username: %d members updated', len(changed))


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
    if secret_pages.person_of(key) and not page_db.open:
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
