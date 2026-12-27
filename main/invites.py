"""The clubs nobody gets into by themselves (clubs.BY_INVITATION): the Agents
(Lipis, 2026-12-27). There is one way in:

1. A member invites somebody. They hear of it after QUIET, so what was sent by a
   slip is taken back and nobody ever knows.
2. They read the rules and say yes or no. A no needs no reason and leaves them
   exactly as they were.
3. A yes goes to the club's captain at once, as somebody is standing at the door,
   and the captain says yes or no too. The captain's own invitation needs only
   the first yes. Founders and admins can answer in the captain's place, but
   nobody answers for themselves; the admins hear of it when no captain does.
4. A no, of either, can be taken back for QUIET. Then the others hear.

Each person has one invitation at a time. Once it is answered it is forgotten
after KEPT, and until then only whoever sent it or runs the club sees how it went.
What the captain said no to, only whoever runs the club asks again before that.

The pages are in control/invite.py."""

import collections
from datetime import datetime
from datetime import timedelta

import flask
from google.appengine.ext import deferred
from google.appengine.ext import ndb

import club_notify
import clubs
import i18n
import model
import push

QUIET = timedelta(minutes=10)
SLACK = timedelta(seconds=5)  # more for the task, as no two clocks agree
KEPT = timedelta(days=7)

ASKED, YES, NO, REFUSED, IN = 'asked', 'yes', 'no', 'refused', 'in'
WAITS = (ASKED, YES)  # for somebody to answer
AT_ONCE = (YES, IN)  # news that can't wait
GONE = 'gone'

# by: the id of whoever sent it. at: since when it is in this state. told: whoever
# had to hear of it has.
Invite = collections.namedtuple('Invite', 'by state at told')


###############################################################################
# Who may do what
###############################################################################
def is_member(user_db, club):
  return bool(user_db and user_db.active and club in user_db.club_tags_keys())


def decides(user_db, club):
  """The captain, and the founders and the admins in the captain's place."""
  return bool(user_db and user_db.active and (user_db.admin or clubs.runs(user_db, club)))


def can_invite(user_db, club):
  return is_member(user_db, club) or decides(user_db, club)


def can_ask(user_db, club, invite, now):
  """Whether this member can invite somebody whose last invitation is this one
  (None: they have none)."""
  if not can_invite(user_db, club):
    return False
  if not invite:
    return True
  if invite.state in WAITS or not is_out(invite, now):
    return False
  return invite.state != REFUSED or decides(user_db, club)


def can_take_back(user_db, club, invite):
  """Until it is answered: whoever sent it, or runs the club."""
  mine = bool(user_db) and invite.by == user_db.key.id()
  return invite.state == ASKED and (mine or decides(user_db, club))


def is_out(invite, now):
  """Whether the news has left: from then on it can't be taken back quietly."""
  return invite.told or now >= invite.at + QUIET


def known(invite, now):
  """The state everybody else knows of: a no that can still be taken back hasn't
  been said yet."""
  if is_out(invite, now):
    return invite.state
  return {NO: ASKED, REFUSED: YES}.get(invite.state, invite.state)


def captain(club):
  """The club's captain, None while it has none."""
  owner_dbs = [db for db in model.User.query(model.User.owns == club) if db.active]
  return clubs.owners(owner_dbs).get(club)


def needs_captain(club, by_id):
  """Whether a yes to an invitation of this member waits for one more: not when
  the captain sent it. With no captain, whoever runs the club is as good."""
  captain_db = captain(club)
  if captain_db:
    return captain_db.key.id() != by_id
  return not decides(model.User.get_by_id(by_id), club)


###############################################################################
# Reading them
###############################################################################
def _key(club):
  return ndb.Key(model.ClubInvites, club)


def _kept(club_db, now):
  """{member id: Invite}, without the ones that are long over."""
  found = {}
  for user_id, one in ((club_db and club_db.people) or {}).items():
    invite = Invite(one['by'], one['state'], datetime.fromisoformat(one['at']), one['told'])
    if invite.state in WAITS or now < invite.at + KEPT:
      found[int(user_id)] = invite
  return found


def _standing(invite, user_db, club):
  """The invitation, or None when it says nothing about them any more: they got
  in some other way, or were let in and have left since."""
  if not invite or not user_db or not user_db.active:
    return None
  return invite if (invite.state == IN) == is_member(user_db, club) else None


def of(user_db, club, now):
  """A member's invitation, or None."""
  if not user_db:
    return None
  return _standing(_kept(_key(club).get(), now).get(user_db.key.id()), user_db, club)


def everyone(club, now):
  """[(member, their invitation)], in the order something last happened."""
  invites = _kept(_key(club).get(), now)
  user_dbs = ndb.get_multi([ndb.Key(model.User, user_id) for user_id in invites])
  rows = [(db, _standing(invites[db.key.id()], db, club)) for db in user_dbs if db]
  return sorted((row for row in rows if row[1]), key=lambda row: row[1].at)


###############################################################################
# What happens to one
###############################################################################
@ndb.transactional(xg=True)
def _save(club, user_id, step, now):
  """step() gets the member's invitation (None: they have none) and says what
  becomes of it: another one, GONE, or None to leave it as it is. Returns that."""
  user_db = ndb.Key(model.User, user_id).get(use_cache=False)
  if not user_db or not user_db.active:
    return None
  club_db = _key(club).get(use_cache=False) or model.ClubInvites(id=club)
  invites = _kept(club_db, now)
  invite = step(_standing(invites.pop(user_id, None), user_db, club))
  if not invite:
    return None
  if invite != GONE:
    invites[user_id] = invite
    if invite.state == IN and not is_member(user_db, club):
      user_db.clubs = clubs.clean(list(user_db.clubs) + [club], owns=user_db.owns)
      user_db.put()
  club_db.people = {
    str(key): dict(one._asdict(), at=one.at.isoformat()) for key, one in invites.items()
  }
  club_db.put()
  return invite


def _change(club, user_id, step, now, did_db):
  """_save(), and the news of it for whoever has to hear, but for whoever did it."""
  invite = _save(club, user_id, step, now)
  if invite and invite != GONE and not invite.told:
    wait = 0 if invite.state in AT_ONCE else int((QUIET + SLACK).total_seconds())
    deferred.defer(news, club, user_id, invite.at.isoformat(), did_db.key.id(), _countdown=wait)
  return invite


def ask(club, by_db, user_id, now):
  """A member invites somebody."""

  def step(invite):
    if not can_ask(by_db, club, invite, now):
      return None  # somebody else was faster
    return Invite(by_db.key.id(), ASKED, now, False)

  user_db = model.User.get_by_id(user_id)
  if not user_db or user_db.outsider or user_db.key == by_db.key or is_member(user_db, club):
    return None
  return _change(club, user_id, step, now, by_db)


def take_back(club, by_db, user_id, now):
  def step(invite):
    return GONE if invite and can_take_back(by_db, club, invite) else None

  return _change(club, user_id, step, now, by_db)


def answer(club, user_db, yes, now):
  """What the invited one says. While they wait for the captain they can still
  say no."""
  read = of(user_db, club, now)
  if not read:
    return None
  said = NO if not yes else YES if needs_captain(club, read.by) else IN

  def step(invite):
    if not invite or invite.by != read.by or invite.state not in ((ASKED,) if yes else WAITS):
      return None
    return invite._replace(state=said, at=now, told=False)

  return _change(club, user_db.key.id(), step, now, user_db)


def answer_again(club, user_db, now):
  """The undo of their no: the question is there again."""

  def step(invite):
    if not invite or invite.state != NO or is_out(invite, now):
      return None
    return invite._replace(state=ASKED, at=now, told=True)

  return _change(club, user_db.key.id(), step, now, user_db)


def decide(club, by_db, user_id, yes, now):
  """The last word, on somebody who said yes."""

  def step(invite):
    if not invite or invite.state != YES:
      return None
    return invite._replace(state=IN if yes else REFUSED, at=now, told=False)

  if not decides(by_db, club) or user_id == by_db.key.id():
    return None
  return _change(club, user_id, step, now, by_db)


def decide_again(club, by_db, user_id, now):
  """The undo of the captain's no: they are at the door again."""

  def step(invite):
    if not invite or invite.state != REFUSED or is_out(invite, now):
      return None
    return invite._replace(state=YES, at=now, told=True)

  if not decides(by_db, club) or user_id == by_db.key.id():
    return None
  return _change(club, user_id, step, now, by_db)


@ndb.transactional()
def forget(user_ids):
  """These members are gone, or got into a club some other way: an invitation they
  had is nothing any more."""
  for club in clubs.BY_INVITATION:
    club_db = _key(club).get(use_cache=False)
    if club_db and any(str(user_id) in club_db.people for user_id in user_ids):
      club_db.people = {key: one for key, one in club_db.people.items() if int(key) not in user_ids}
      club_db.put()


###############################################################################
# Who hears what
###############################################################################
def news(club, user_id, at, did_id, now=None):
  """What became of an invitation at that moment, if nothing has happened to it
  since. Said once, and not to whoever did it. Returns how many heard."""
  club_notify.ensure_config()
  now = now or datetime.utcnow()

  def step(invite):
    if not invite or invite.told or invite.at.isoformat() != at:
      return None
    return invite._replace(told=True) if invite.state in AT_ONCE or is_out(invite, now) else None

  invite = _save(club, user_id, step, now)
  if not invite:
    return 0
  user_db, by_db = ndb.get_multi([ndb.Key(model.User, key) for key in (user_id, invite.by)])
  captain_db = captain(club) if invite.state in AT_ONCE else None
  to_dbs = {
    ASKED: [user_db],
    YES: [captain_db],
    NO: [by_db],
    REFUSED: [user_db, by_db],
    IN: [user_db, by_db, captain_db],
  }[invite.state]
  people = {db.key.id(): db for db in to_dbs if db and db.key.id() != did_id}
  heard = sum(_send(to_db, club, invite, user_db) for to_db in people.values())
  if invite.state == YES and not heard:
    # Somebody has to open the door.
    with push.in_lang(user_db):
      url = _url(club, invite, mine=False)
    title = '%s took the red pill' % (user_db.nickname or user_db.name)
    body = 'They want in the %s. Approve or reject.' % club_name(club)
    heard = push.to_admins(title, body, url, tag=_tag(club, user_db), skip=user_id)
  return heard


def _send(to_db, club, invite, user_db):
  mine = to_db.key == user_db.key
  with push.in_lang(to_db):
    title, body = text(club, invite.state, user_db, mine)
    url = _url(club, invite, mine)
  return push.send(to_db, title, body, url, tag=_tag(club, user_db), again=True)


def text(club, state, user_db, mine):
  """(title, body) in the language of the moment, for the invited one (mine) or
  for whoever else hears of it."""
  _ = i18n.gettext
  name = user_db.nickname or user_db.name
  if state == ASKED:
    # Nothing about the club: it shows on a locked screen.
    return _('Ξύπνα, {name}…', name=name), _('Έχεις πρόσκληση. Κόκκινο ή μπλε;')
  if state == YES:
    body = _('Θέλει να μπει στο club {club}. Εγκρίνεις;', club=club_name(club))
    return _('{name} πήρε το κόκκινο χάπι', name=name), body
  if state == NO:
    return _('{name} πήρε το μπλε χάπι', name=name), _('Όλα είναι όπως πριν.')
  if state == REFUSED:
    title = 'Access denied' if mine else 'Access denied: %s' % name
    return title, _('Η πόρτα έμεινε κλειστή αυτή τη φορά. Όλα είναι όπως πριν.')
  if mine:
    return 'Access granted', _('Η πόρτα άνοιξε. Είσαι μέσα.')
  return _('{name} είναι μέσα.', name=name), 'Access granted'


def club_name(club):
  return i18n.gettext(next(name for key, _icon, name in clubs.CLUBS if key == club))


def _url(club, invite, mine):
  if mine:
    return flask.url_for('club_invitation', key=club)
  return flask.url_for('club_%s' % club) + ('#requests' if invite.state == YES else '#invite')


def _tag(club, user_db):
  return 'invite-%s-%s' % (club, user_db.key.id())
