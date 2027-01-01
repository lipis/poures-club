"""The lobby of a special night: a sofa, a fire, champagne and sushi, for whoever comes for
the evening and doesn't play. Its room is the one of the lobby of all the clubs (control/lobby.py),
and in the code what only the night has is called the lounge. How it works:

1. Whoever runs the night writes a name, or takes it from their contacts, and the guest is on
   the list. Nobody has to say anything, for the ones without a phone.
2. Each of them has a link of their own, to send on WhatsApp, and there is one for everybody
   (control/lounge.py). It opens with no account. One tap says that they come, and another one
   which sushi to keep for them.
3. The night has the list next to its players, and never among them.

A guest is only a name: they are in no club, and nothing here knows of the seats, the money or
the start of the game. All of it is in a model.Lounge of its own, so that a tap in the lobby
can never touch the night."""

import util

from google.appengine.ext import ndb

import model
import poker

YES, NO = 'yes', 'no'  # what they said themselves. Who hasn't said anything is on the list too.
MOST = 80  # guests, also those that were taken off

# What is on the board, in its order: the key of each piece and its name.
SUSHI = {
  'salmon': 'Σολομός',
  'tuna': 'Τόνος',
  'prawn': 'Γαρίδα',
  'avocado': 'Αβοκάντο',
}


def of(night_db):
  """What there is of its lobby. Nothing is saved before somebody is on the list."""
  return model.Lounge.get_by_id(night_db.key.id()) or model.Lounge()


def called(guests, guest_id):
  return next((one for one in guests if one['id'] == guest_id), None) if guest_id else None


def member(guests, user_db):
  """The one of a member of the site, once they said something with their account."""
  user_id = user_db.key.id() if user_db else None
  return next((one for one in guests if one['user'] == user_id), None) if user_id else None


def coming(lounge_db):
  """Everybody who is on the list and hasn't said no."""
  return [one for one in lounge_db.guests if not one['off'] and one['said'] != NO]


def number(lounge_db, guest):
  """Of their coat, from one: theirs for good."""
  return [one['id'] for one in lounge_db.guests].index(guest['id']) + 1


def board(lounge_db):
  """[(the key of a piece, how many want it)], for whoever orders."""
  picks = [one['sushi'] for one in coming(lounge_db)]
  return [(piece, picks.count(piece)) for piece in SUSHI if piece in picks]


###############################################################################
# Taps
###############################################################################
def _change(night_db, change):
  """change() gets a copy of the list to write in, and says what to give back."""
  key = ndb.Key(model.Lounge, night_db.key.id())

  @ndb.transactional()
  def run():
    lounge_db = key.get() or model.Lounge(key=key)
    guests = [dict(one) for one in lounge_db.guests]
    result = change(guests)
    if guests != lounge_db.guests:
      lounge_db.guests = guests
      lounge_db.put()
    return result

  return run()


def _new(guests, name, user_id=None, said=''):
  guest = {
    'id': util.uuid()[:12],
    'name': name,
    'user': user_id,
    'said': said,
    'sushi': '',
    'off': False,
  }
  guests.append(guest)
  return guest


def _same_name(guests, name):
  """Somebody with that name who is only written down so far."""
  for one in guests:
    if one['name'].casefold() == name.casefold() and not (one['said'] or one['user'] or one['off']):
      return one
  return None


def write_down(night_db, name):
  """Whoever runs the night puts somebody on the list. Returns whether there was a name."""
  name = poker.guest_name(name)

  def change(guests):
    if name and len(guests) < MOST and not _same_name(guests, name):
      _new(guests, name)

  _change(night_db, change)
  return bool(name)


def take_off(night_db, guest_id, off=True):
  """Off the list, or back on it as they were."""

  def change(guests):
    guest = called(guests, guest_id)
    if guest:
      guest['off'] = off

  _change(night_db, change)


def answer(night_db, said, guest_id=None, name='', user_db=None):
  """A guest says whether they come. Without a link of their own they are new, unless it is
  the name of somebody who is written down and hasn't answered. Returns their id, or None."""
  name = poker.guest_name(user_db.nickname or user_db.name if user_db else name)
  user_id = user_db.key.id() if user_db else None

  def change(guests):
    guest = member(guests, user_db) or called(guests, guest_id)
    if not guest and name:
      guest = _same_name(guests, name)
      if not guest and said == YES and len(guests) < MOST:
        guest = _new(guests, name)
    if not guest:
      return None
    guest['said'], guest['off'] = said, False
    if user_id:
      guest['user'], guest['name'] = user_id, name
    return guest['id']

  return _change(night_db, change)


def keep_sushi(night_db, guest_id, piece):
  """The piece that is kept for them. A second tap on it lets go of it."""

  def change(guests):
    guest = called(guests, guest_id)
    if guest and piece in SUSHI:
      guest['sushi'] = '' if guest['sushi'] == piece else piece

  _change(night_db, change)


def toast(night_db):
  """Somebody opened the champagne. Returns how many times it was, by now."""
  key = ndb.Key(model.Lounge, night_db.key.id())

  @ndb.transactional()
  def run():
    lounge_db = key.get() or model.Lounge(key=key)
    lounge_db.toasts += 1
    lounge_db.put()
    return lounge_db.toasts

  return run()
