"""Who comes to the dinner of a bet (bets.py), with nothing of App Engine in it.

The two of the bet do, and from the moment that it is over, with or without a day for the
dinner (Lipis, 2026-12-28: "easier on how to invite more people to the table, even if it's
not settled"):

1. The two invite whoever they want. A member is a tap on a face, and somebody who isn't on
   the site gets a link of their own.
2. Any other member asks to come, and one of the two says yes or no.
3. "What do you drink?" is the only question. Whoever answers it is coming, or wants to
   (bet_order.pick).
4. Whoever can't come after all says so, and may change their mind: the two wanted them.

There are MOST places, and an invitation keeps one. Who asks and who comes is news at once.
Nobody hears that they are invited, that the two said no or that somebody can't come before
QUIET, so a tap by a slip is taken back with another one and nobody ever knows
(docs/decisions.md). Until it is out, by_two() and by_guest() say what the others see."""

import collections
from datetime import datetime
from datetime import timedelta

MOST = 8  # next to the two of the bet
QUIET = timedelta(minutes=10)

INVITED, ASKED, YES, CANT, NO = 'invited', 'asked', 'yes', 'cant', 'no'
AT_ONCE = (ASKED, YES)  # news that can't wait
KEEPS = (INVITED, YES)  # a place at the table

# id: of the member, or x1, x2 and so on for whoever isn't on the site. said: where they are,
# and was where they were before. at: since when, None from before it was saved. told:
# whoever had to hear of it has. Only somebody who isn't on the site has a name, how the two
# call them, a key, the secret of their link, and a phone to send it to, which is kept until
# the dinner is over. Before 28 December 2026 they had none of the three. user: the member
# (bets.py).
Guest = collections.namedtuple(
  'Guest', 'id said at told was name key phone user', defaults=(None,) * 5
)


###############################################################################
# As they are saved (model.BetDinner)
###############################################################################
def load(saved):
  """{id: Guest}, in the order that they came."""
  found = {}
  for guest_id, one in saved.items():
    if isinstance(one, str):  # only that, before 28 December 2026
      one = {'said': one, 'told': True}
    at = one.get('at')
    found[guest_id] = Guest(
      guest_id,
      one['said'],
      at and datetime.fromisoformat(at),
      one.get('told', False),
      *(one.get(name) for name in ('was', 'name', 'key', 'phone')),
    )
  return found


def save(guests):
  saved = {}
  for guest in guests.values():
    one = guest._asdict()
    del one['id'], one['user']
    one['at'] = guest.at and guest.at.isoformat()
    saved[guest.id] = {name: value for name, value in one.items() if value}
  return saved


###############################################################################
# What everybody sees
###############################################################################
def is_out(guest, now, start=None):
  """Whether the others know. Once the dinner starts nothing waits."""
  if guest.told or guest.said in AT_ONCE:
    return True
  return now >= guest.at + QUIET or bool(start and now >= start)


def by_two(guest, now, start=None):
  """Where a guest is for the two, and for the table: whoever can't come is still coming
  until that is out."""
  return guest.was if guest.said == CANT and not is_out(guest, now, start) else guest.said


def by_guest(guest, now, start=None):
  """Where they are for themselves, None for nowhere: what the two did isn't out yet."""
  if guest.said in (INVITED, NO) and not is_out(guest, now, start):
    return guest.was
  return guest.said


def is_outside(guest):
  """Whether they aren't on the site."""
  return not guest.id.isdecimal()


def taken(guests):
  """How many of the places."""
  return len([guest for guest in guests.values() if guest.said in KEEPS])


def next_id(guests):
  """The id of one more who isn't on the site, or None. It is on the button that adds them,
  so that the same tap again doesn't add two."""
  free = ['x%d' % n for n in range(1, MOST + 1) if 'x%d' % n not in guests]
  return free[0] if free and taken(guests) < MOST else None


###############################################################################
# What happens: the guests as it leaves them, or None when it changes nothing
###############################################################################
def _with(guests, guest):
  return {**guests, guest.id: guest}


def _without(guests, guest_id):
  return {other_id: guest for other_id, guest in guests.items() if other_id != guest_id}


def _moved(guest, said, now):
  return guest._replace(said=said, at=now, told=False, was=guest.said)


def _back(guest):
  """Where they were, and nobody has heard of anything."""
  return guest._replace(said=guest.was, told=True, was=None)


def invite(guests, guest_id, now, start=None):
  """The two want them there. For somebody who asked that is the yes, and it takes a no
  back that isn't out."""
  guest = guests.get(guest_id)
  if guest and guest.said == NO and not is_out(guest, now, start):
    return _with(guests, _back(guest))
  if guest and by_two(guest, now, start) in KEEPS or taken(guests) >= MOST:
    return None
  if not guest:
    return _with(guests, Guest(guest_id, INVITED, now, False))
  asked = ASKED in (guest.said, guest.was)
  return _with(guests, _moved(guest, YES if asked else INVITED, now))


def refuse(guests, guest_id, now, start=None):
  """The two don't."""
  guest = guests.get(guest_id)
  if not guest or guest.said == NO:
    return None
  if is_outside(guest):  # their link stops working, and there is no other way to tell them
    return _without(guests, guest_id)
  if guest.said == INVITED and not is_out(guest, now, start):
    return _with(guests, _back(guest)) if guest.was else _without(guests, guest_id)
  if guest.said == CANT:
    return None if is_out(guest, now, start) else _with(guests, guest._replace(told=True))
  return _with(guests, _moved(guest, NO, now))


def add(guests, guest_id, name, key, phone, now):
  """Somebody who isn't on the site. The two send them the link, so nobody else has to hear."""
  if guest_id != next_id(guests):
    return None
  return _with(guests, Guest(guest_id, INVITED, now, True, None, name, key, phone))


def come(guests, guest_id, now, start=None):
  """They said what they drink. A no of the two is for good."""
  guest, full = guests.get(guest_id), taken(guests) >= MOST
  if not guest:
    return None if full else _with(guests, Guest(guest_id, ASKED, now, False))
  if guest.said == INVITED:
    return _with(guests, _moved(guest, YES, now))
  if guest.said == NO and guest.was == INVITED:
    return None if guest.told else _with(guests, guest._replace(told=True))  # too late
  if guest.said != CANT or full:
    return None
  if guest.was == YES and not is_out(guest, now, start):
    return _with(guests, _back(guest))
  return _with(guests, _moved(guest, YES, now))


def cant(guests, guest_id, now, start=None):
  """They can't come, or don't want to any more."""
  guest = guests.get(guest_id)
  if not guest:
    return None
  if guest.said == ASKED:
    return _without(guests, guest_id)
  if by_guest(guest, now, start) not in KEEPS:
    return None
  if guest.said == NO:  # so nobody has to hear of anything
    return _with(guests, guest._replace(said=CANT, told=True))
  return _with(guests, _moved(guest, CANT, now))


def forget_phones(guests):
  """The dinner is over, and there is nothing more to send to anybody."""
  return {guest_id: guest._replace(phone=None) for guest_id, guest in guests.items()}


def heard(guests, guest_id, said, at, now, start=None):
  """The news has left, if it is still that one and nobody has heard it."""
  guest = guests.get(guest_id)
  if not guest or (guest.said, guest.at) != (said, at) or guest.told:
    return None
  if not is_out(guest, now, start):
    return None
  return _with(guests, guest._replace(told=True))
