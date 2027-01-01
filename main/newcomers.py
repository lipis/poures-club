"""Whoever is new on the site, for whoever has the runners and the riders of the Academy
(Lipis, 2026-12-30: to see "the new users, when they came and what to do with them").

1. New is whoever is in the lobby (User.in_lobby): they came in with their Google account, and
   they are in no club. The guests of somebody's own page or team have no place in the lobby, so
   they aren't here either.
2. Nobody is put in a club from here. Whoever has the Academy says yes or no to those who ask for
   running or for riding (academy.CLUBS). Or they call somebody new to one of the two, and the
   new one gets in with a yes of their own. Both are what a captain does (invites.py).
3. Or they fit somewhere else, as many come for another club. Then the bench never asks about
   them again (Lipis, 2026-12-31: "just don't make them appear in other things"), and after NEW it
   stops asking by itself. It is only the bench that forgets them: they are in the lobby as before,
   they hear nothing, and once they ask for running or for riding they wait here like everybody
   who does. Whoever is at the door of another club has said so themselves, and isn't here for as
   long as they are there. Nobody says which one it is.
4. Until one of these they are one of the things that wait (branch_desk.py), which also keeps
   who was seen to."""

import collections
from datetime import datetime
from datetime import timedelta

import academy
import branch_desk
import invites
import model
import slam_store

BRANCH = 'academy'  # its key in branches.BRANCHES
NEW = timedelta(days=30)

# Somebody with, of academy.CLUBS, those that they ask to get into (asks), those that they were
# called to and haven't answered (called), those they got into today (inside) and those that they
# can still be called to (free).
Row = collections.namedtuple('Row', 'member asks called inside free')

# waits: the Rows of whoever waits: those who ask, the one who has waited longer first, and then
# those who are new, the last to come first. today: of whoever was called or got in today. called:
# of whoever was called before that and hasn't answered.
Desk = collections.namedtuple('Desk', 'waits today called')


def came_on(user_db):
  """The day in Greece, None for whoever hasn't come yet."""
  return slam_store.local_date(user_db.signed_up) if user_db.signed_up else None


def is_new(user_db, today):
  return bool(user_db.signed_up) and today - came_on(user_db) <= NEW


def _mark(user_id):
  return 'new-%s' % user_id


def mark(user_db):
  """What is kept of whoever was seen to."""
  return _mark(user_db.key.id())


def _row(user_db, invited):
  """invited: {club: their invitation}."""
  clubs = {
    state: [club for club in academy.CLUBS if club in invited and invited[club].state == state]
    for state in (invites.YES, invites.ASKED, invites.IN)
  }
  free = [
    club
    for club in academy.CLUBS
    if club not in user_db.club_tags_keys()
    and not (club in invited and invited[club].state in invites.WAITS)
  ]
  return Row(user_db, clubs[invites.YES], clubs[invites.ASKED], clubs[invites.IN], free)


def _elsewhere(now):
  """The marks of whoever has asked to get into a club that isn't one of the two."""
  asking = invites.asking(now)
  return {_mark(user_id) for user_id, clubs in asking.items() if set(clubs) - set(academy.CLUBS)}


def desk(me, now=None):
  """The Desk of whoever is looking. They never answer for themselves."""
  now, today = now or datetime.utcnow(), slam_store.today()
  settled = {*branch_desk.seen_to(BRANCH), *_elsewhere(now)}
  invited, people = collections.defaultdict(dict), {}
  for club in academy.CLUBS:
    for user_db, invite in invites.everyone(club, now):
      if user_db.key != me.key:
        people[user_db.key] = user_db
        invited[user_db.key][club] = invite
  lobby = sorted(
    (db for db in model.User.members() if db.in_lobby and is_new(db, today)),
    key=lambda db: db.signed_up,
    reverse=True,
  )
  asking, new, done, called = [], [], [], []
  for user_db in {db.key: db for db in (*people.values(), *lobby)}.values():
    row, theirs = _row(user_db, invited[user_db.key]), invited[user_db.key].values()
    moved = any(
      invite.state in (invites.ASKED, invites.IN) and slam_store.local_date(invite.at) == today
      for invite in theirs
    )
    if row.asks:
      asking.append((min(invite.at for invite in theirs if invite.state == invites.YES), row))
    elif moved:
      done.append(row)
    elif row.called:
      called.append(row)
    elif user_db.in_lobby and is_new(user_db, today) and mark(user_db) not in settled:
      new.append(row)
  asking = [row for _at, row in sorted(asking, key=lambda one: one[0])]
  return Desk(asking + new, done, called)


def things(me):
  """Those who wait, for the waits() of the branch. Of whoever asks for a club they hear like
  its captain does, and at once."""
  return [
    branch_desk.Thing(mark(row.member), 'new', row.member, told=bool(row.asks))
    for row in desk(me).waits
  ]


###############################################################################
# What to do with them
###############################################################################
def see_to(user_db):
  branch_desk.see_to(BRANCH, [mark(user_db)], slam_store.today())


def answer(me, user_db, club, yes, now):
  """To what they ask. Returns whether it was done: a captain may have been faster."""
  if club not in academy.CLUBS or not invites.decide(club, me, user_db.key.id(), yes, now):
    return False
  see_to(user_db)
  return True


def call(me, user_db, club, now):
  """To one of the two. Returns whether it was done."""
  if club not in academy.CLUBS or not invites.ask(club, me, user_db.key.id(), now):
    return False
  see_to(user_db)
  return True


def call_off(me, user_db, club, now):
  """The Undo of that."""
  if club in academy.CLUBS and invites.take_back(club, me, user_db.key.id(), now):
    branch_desk.bring_back(BRANCH, [mark(user_db)])


def ignore(user_db):
  """They fit elsewhere."""
  see_to(user_db)


def bring_back(user_db):
  """The Undo of that."""
  branch_desk.bring_back(BRANCH, [mark(user_db)])


def came(user_db):
  """Somebody signed up."""
  if user_db.in_lobby:
    branch_desk.queue_tell(BRANCH)
