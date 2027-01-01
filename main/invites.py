"""Who gets into a club, and who says so (Lipis, 2026-12-27 and 30: "the owner has to
approve. There's no other way to get in"). It takes two: whoever wants in, and whoever has
the club. Nobody gets in alone, and nobody is put in. There are two ways to start.

They knock, with one tap on the club's page, in the lobby, on their profile or at the end
of the tour. The captain hears after SLIP, so that a club tapped by a slip is no news, and
opens or not. Nothing else opens a door. The one exception is whoever runs a club that has
no captain: there is nobody else to ask.

Or somebody calls them: whoever runs the club, and in the clubs by invitation
(clubs.BY_INVITATION), the Agents, every member. There it is the only way in, so nobody
knocks.

1. They hear of it after QUIET, so what was sent by a slip is taken back and nobody ever
   knows.
2. They say yes or no. A no needs no reason and leaves them exactly as they were. Whoever
   knocks after they were called has said yes.
3. With a yes to the captain they are in. With a yes to anybody else they are at the door,
   and the captain hears at once.

Whoever isn't on the site yet is called by hand, on WhatsApp, with a way in that is only theirs
(academy_calls.py). Only whoever has the last word sends one, so a yes to it is a yes to the
captain: welcome().

At the door it is the same for everybody. The captain says yes or no. Founders and admins
can answer in the captain's place, but nobody answers for themselves; the admins hear of it
when no captain does. A no, of either, can be taken back for QUIET. Then the others hear.
For running and riding whoever has the Academy (academy.py) is as good as the captain, and
sees to it from its bench.

In each club a person has one invitation at a time, and a knock is one from
themselves. Once it is answered it is forgotten after KEPT, and until then only
whoever sent it or runs the club sees how it went. After the captain's no they knock
again when that time is over, and only whoever runs the club asks them before that.

While a club is locked (clubs.LOCKED) nobody knocks. Whoever was at its door already still
gets their answer, and it still calls whom it wants.

The pages are in control/invite.py, and the knock is in control/club_join.py."""

import collections
from datetime import datetime
from datetime import timedelta

import flask
from google.appengine.api import memcache
from google.appengine.ext import deferred
from google.appengine.ext import ndb

import academy
import academy_store
import club_notify
import clubs
import i18n
import model
import push
import task

SLIP = timedelta(seconds=push.JOINED_DELAY)
QUIET = timedelta(minutes=10)
SLACK = timedelta(seconds=5)  # more for the task, as no two clocks agree
KEPT = timedelta(days=7)

ASKED, YES, NO, REFUSED, IN = 'asked', 'yes', 'no', 'refused', 'in'
WAITS = (ASKED, YES)  # for somebody to answer
AT_ONCE = (YES, IN)  # news that can't wait
GONE = 'gone'

# by: the id of whoever sent it, their own for a knock. at: since when it is in this
# state. told: whoever had to hear of it has.
Invite = collections.namedtuple('Invite', 'by state at told')

# How a member stands with a club, as far as they know: 'in', 'called' (the member with the
# id `by` wants them in, and they haven't answered), 'waits' at its door, 'locked' (there is
# no door to knock at), 'shut' (it was a no, and they can knock again at `again`) or 'out'.
Stand = collections.namedtuple('Stand', 'how again by', defaults=(None, None))


###############################################################################
# Who may do what
###############################################################################
def is_member(user_db, club):
  return bool(user_db and user_db.active and club in user_db.club_tags_keys())


def keeps(user_db, club):
  """Whether this member has the last word on who gets in: the captain, a new one at the end
  of their training, and for running and riding whoever has the Academy too."""
  if not user_db or not user_db.active:
    return False
  return club in user_db.open_clubs or academy.keeps(user_db, club)


def keepers(club):
  """Everybody who does, to hear who is at the door. Nobody in a club without any of them:
  there whoever decides() is as good."""
  branch = academy_store.branch() if club in academy.CLUBS else None
  owner_db = branch.owner if branch and academy.manages(branch.owner) else None
  return list({db.key: db for db in (captain(club), owner_db) if db}.values())


def decides(user_db, club):
  """Whoever has the last word, and the founders and the admins in their place."""
  if not user_db or not user_db.active:
    return False
  return bool(user_db.admin or keeps(user_db, club) or clubs.runs(user_db, club))


def opens(user_db, club):
  """Whether they get in with the knock: there is nobody else to say yes."""
  return decides(user_db, club) and all(db.key == user_db.key for db in keepers(club))


def can_invite(user_db, club):
  """Whoever runs the club, and where that is the only way in every member."""
  return decides(user_db, club) or (club in clubs.BY_INVITATION and is_member(user_db, club))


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


def reads(invite, now):
  """The state they know of themselves: what they said they know."""
  return invite.state if invite.state == NO else known(invite, now)


def is_open(invite, now):
  """Whether they can say yes: also after a no that can still be taken back."""
  return invite.state == ASKED or (invite.state == NO and not is_out(invite, now))


def captain(club):
  """The club's captain, None while it has none. One who is still at their training
  (training.py) opens to nobody yet, so until then it is as if it had none."""
  owner_dbs = [db for db in model.User.query(model.User.owns == club) if db.active]
  captain_db = clubs.owners(owner_dbs).get(club)
  return captain_db if captain_db and club in captain_db.open_clubs else None


def needs_captain(club, by_id):
  """Whether a yes to an invitation of this member waits for one more: not when whoever
  sent it has the last word."""
  by_db = model.User.get_by_id(by_id)
  return not (keeps(by_db, club) if keepers(club) else decides(by_db, club))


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
  in some other way, or were let in and have left since, or work for somebody from
  outside by now (teams.py), which is no way into a club."""
  if not invite or not user_db or not user_db.active or user_db.outsider:
    return None
  return invite if (invite.state == IN) == is_member(user_db, club) else None


def of(user_db, club, now):
  """A member's invitation, or None."""
  if not user_db:
    return None
  return _standing(_kept(_key(club).get(), now).get(user_db.key.id()), user_db, club)


def _every_club(now):
  """[(club, its invitations)]"""
  club_dbs = ndb.get_multi([_key(club) for club in clubs.KEYS])
  return [(club, _kept(club_db, now)) for club, club_db in zip(clubs.KEYS, club_dbs)]


def stand(user_db, club, invite, now):
  """How they stand with a club where this is their invitation (None: they have none)."""
  if is_member(user_db, club):
    return Stand('in')
  state = reads(invite, now) if invite else None
  if state == ASKED and is_out(invite, now):
    return Stand('called', by=invite.by)
  if state == YES:
    return Stand('waits')
  if clubs.is_locked(club):
    return Stand('locked')
  return Stand('shut', again=invite.at + KEPT) if state == REFUSED else Stand('out')


def stands(user_db, now):
  """{club: how they stand with it}, for all of them."""
  return {
    club: stand(user_db, club, _standing(invites.get(user_db.key.id()), user_db, club), now)
    for club, invites in _every_club(now)
  }


def states(club, now):
  """{member id: the state of their invitation to it}, for the admins."""
  return {db.key.id(): invite.state for db, invite in everyone(club, now)}


def asking(now):
  """{member id: the clubs that they are at the door of}, for the admins."""
  found = collections.defaultdict(list)
  for club, invites in _every_club(now):
    for user_id, invite in invites.items():
      if invite.state == YES:
        found[user_id].append(club)
  return found


def waiting(user_db, now):
  """{club: how many are at its door}, for the ones this member can let in."""
  found = {}
  for club, invites in _every_club(now):
    if any(invite.state == YES for invite in invites.values()) and decides(user_db, club):
      count = sum(
        invite.state == YES and other_db.key != user_db.key
        for other_db, invite in everyone(club, now)
      )
      if count:
        found[club] = count
  return found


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
      user_db.put_in(club)
      user_db.put()
  club_db.people = {
    str(key): dict(one._asdict(), at=one.at.isoformat()) for key, one in invites.items()
  }
  club_db.put()
  return invite


def _change(club, user_id, step, now, did_db):
  """_save(), and the news of it for whoever has to hear, but for whoever did it."""
  invite = _save(club, user_id, step, now)
  if not invite or invite == GONE:
    return invite
  if club == clubs.TENNIS and invite.state == IN:
    task.task_calculate_rank()
  if not invite.told:
    did_id = did_db.key.id()
    wait = timedelta() if invite.state in AT_ONCE else QUIET + SLACK
    if _knocked(invite, user_id, did_id):
      wait = SLIP
    wait = int(wait.total_seconds())
    deferred.defer(news, club, user_id, invite.at.isoformat(), did_id, _countdown=wait)
  return invite


def _knocked(invite, user_id, did_id):
  """Whether all that happened is that they came to the door themselves."""
  return invite.by == user_id == did_id


def knock(club, user_db, now):
  """They want in: at the door, or straight in if it opens to them. For whoever was called
  it is their yes."""
  if club not in clubs.KEYS or club in clubs.BY_INVITATION or is_member(user_db, club):
    return None
  read = of(user_db, club, now)
  if read and is_open(read, now):
    return answer(club, user_db, True, now)
  if clubs.is_locked(club) or (club in clubs.CLOSED and not user_db.in_crew):
    return None  # there is no door, or none that they know of
  user_id = user_db.key.id()
  state = IN if opens(user_db, club) else YES

  def step(invite):
    if invite and invite.state != NO and (invite.state, state) != (YES, IN):
      return None  # they are there already, or it was the captain's no
    return Invite(user_id, state, now, False)

  return _change(club, user_id, step, now, user_db)


def walk_away(club, user_db, now):
  """They don't want in after all."""
  user_id = user_db.key.id()
  read = of(user_db, club, now)
  if read and read.state == YES and read.by != user_id:
    return answer(club, user_db, False, now)  # whoever called them hears

  def step(invite):
    return GONE if invite and invite.by == user_id and known(invite, now) == YES else None

  return _change(club, user_id, step, now, user_db)


def ask(club, by_db, user_id, now):
  """A member calls somebody. For whoever is at the door already it is the yes they wait
  for, if it comes from somebody who can open."""

  def step(invite):
    if not can_ask(by_db, club, invite, now):
      return None  # somebody else was faster
    return Invite(by_db.key.id(), ASKED, now, False)

  user_db = model.User.get_by_id(user_id)
  if not user_db or user_db.outsider or user_db.key == by_db.key or is_member(user_db, club):
    return None
  came = decide(club, by_db, user_id, True, now)
  return came or _change(club, user_id, step, now, by_db)


def welcome(keys, by_db, user_db, now):
  """They said yes to a call that whoever keeps these clubs sent by hand, so they are in.
  Whoever sent it hears it once for all of them."""
  by_id, heard = by_db.key.id(), False
  for club in keys:
    if user_db.outsider or is_member(user_db, club) or needs_captain(club, by_id):
      continue
    told = heard and all(db.key == by_db.key for db in keepers(club))
    invite = Invite(by_id, IN, now, told)
    _change(club, user_db.key.id(), lambda _was, invite=invite: invite, now, user_db)
    heard = True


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
    if not invite or invite.by != read.by:
      return None
    if not (is_open(invite, now) if yes else invite.state in WAITS):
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
  invite = _change(club, user_id, step, now, by_db)
  if invite:
    memcache.delete(_knock_tag(club, user_id, YES))  # the next one is news again
  return invite


def decide_again(club, by_db, user_id, now):
  """The undo of the captain's no: they are at the door again."""

  def step(invite):
    if not invite or invite.state != REFUSED or is_out(invite, now):
      return None
    return invite._replace(state=YES, at=now, told=True)

  if not decides(by_db, club) or user_id == by_db.key.id():
    return None
  return _change(club, user_id, step, now, by_db)


@ndb.transactional(xg=True)
def forget(user_ids, keys=clubs.KEYS):
  """These members are gone, or an admin fixed which clubs they are in: an invitation they
  had is nothing any more."""
  for club_db in ndb.get_multi([_key(club) for club in keys], use_cache=False):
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
  if _knocked(invite, user_id, did_id):
    # Away and back again is one piece of news.
    if not memcache.add(_knock_tag(club, user_id, invite.state), 1, time=push.JOINED_QUIET):
      return 0
  user_db, by_db = ndb.get_multi([ndb.Key(model.User, key) for key in (user_id, invite.by)])
  keeper_dbs = keepers(club) if invite.state in AT_ONCE else []
  to_dbs = {
    ASKED: [user_db],
    YES: keeper_dbs,
    NO: [by_db],
    REFUSED: [user_db, by_db],
    IN: [user_db, by_db, *keeper_dbs],
  }[invite.state]
  people = {db.key.id(): db for db in to_dbs if db and db.key.id() != did_id}
  did_key = ndb.Key(model.User, did_id)
  heard = sum(_send(to_db, club, invite, user_db, by_db, did_key) for to_db in people.values())
  if invite.state == YES and not heard:
    # Somebody has to open the door.
    with push.in_lang(user_db):
      url = _url(club, invite, user_db, mine=False)
    came = '%s took the red pill' if club in clubs.BY_INVITATION else '%s is at the door'
    title = came % (user_db.nickname or user_db.name)
    body = 'They want in the %s club. Approve or reject.' % i18n.EN.get(_name(club), _name(club))
    heard = push.to_admins(title, body, url, tag=_tag(club, user_db), skip=user_id)
  return heard


def _send(to_db, club, invite, user_db, by_db, did_key):
  mine = to_db.key == user_db.key
  with push.in_lang(to_db):
    title, body = text(club, invite.state, user_db, mine, by_db)
    url = _url(club, invite, user_db, mine)
    if not mine and academy.keeps(to_db, club):
      url = flask.url_for('academy_bench') + '#now'
  return push.send(to_db, title, body, url, tag=_tag(club, user_db), again=True, by=did_key)


def text(club, state, user_db, mine, by_db=None):
  """(title, body) in the language of the moment, for the invited one (mine) or for whoever
  else hears of it. by_db: whoever sent it."""
  _ = i18n.gettext
  name = user_db.nickname or user_db.name
  if club not in clubs.BY_INVITATION:
    if state == ASKED:
      if club in clubs.CLOSED or not by_db:
        # Not a word about the club: it shows on a locked screen.
        return _('Έχεις πρόσκληση'), _('Εδώ δεν λέμε για τι. Άνοιξέ τη να δεις.')
      who = caller(club, by_db)
      return club_name(club), _('{name} σε θέλει στο club. Μπαίνεις;', name=who)
    if state == YES:
      return name, _('Θέλει να μπει στο club {club}. Εγκρίνεις;', club=club_name(club))
    if state == NO:
      return name, _('Είπε όχι στο club {club}. Όλα είναι όπως πριν.', club=club_name(club))
    if state == REFUSED and not mine:
      said = _('Η πόρτα στο club {club} έμεινε κλειστή αυτή τη φορά.', club=club_name(club))
      return name, said
    if state == REFUSED:
      said = _('Η πόρτα έμεινε κλειστή αυτή τη φορά. Όλα είναι όπως πριν.')
      return club_name(club), said
    if mine:
      return club_name(club), _('Η πόρτα άνοιξε. Είσαι μέσα.')
    return _('Νέο μέλος στο club {club}', club=club_name(club)), _('{name} είναι μέσα.', name=name)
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


def caller(club, by_db):
  """Whoever calls somebody, to start a sentence with. A founder signs as one (push.signed),
  and that goes between commas."""
  name = push.signed(by_db, club)
  return name if name == (by_db.nickname or by_db.name) else name + ','


def _name(club):
  return next(name for key, _icon, name in clubs.CLUBS if key == club)


def club_name(club):
  return i18n.gettext(_name(club))


def _url(club, invite, user_db, mine):
  from control.club_home import page_of

  if club in clubs.BY_INVITATION:
    if mine:
      return flask.url_for('club_invitation', key=club)
    return flask.url_for(page_of(club)) + ('#requests' if invite.state == YES else '#invite')
  if mine:
    # Not every club has a page, or one that they can open while they are out of it.
    return (
      flask.url_for(page_of(club))
      if invite.state == IN
      else flask.url_for('club_invitation', key=club)
    )
  part = {YES: 'requests', IN: 'm%d' % user_db.key.id()}.get(invite.state, 'invite')
  return flask.url_for('club_manage', key=club) + '#' + part


def _knock_tag(club, user_id, state):
  return 'knock-%s-%s-%s' % (club, user_id, state)


def _tag(club, user_db):
  return 'invite-%s-%s' % (club, user_db.key.id())
