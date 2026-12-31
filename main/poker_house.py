"""The places of the poker club. Every member has their own, by the name the crew
gives it (poker_store.own_place()), and says what holds in it: its house rules
and what it covers of the deck, the chips and the mat (house_rules.py). Whoever
runs the club can say it for anybody, one place after the other, and changes what
is there (Lipis, 2026-12-30).

Its hand is a race to the royal flush (Lipis, 2026-12-27). All the places share
one deck, so no two of them ever have the same card. A place gets five weak cards
when its owner sets it up, and nobody edits them. For every night that is really
played there, its owner plays a hand against Gus Hansen, and whoever beats him
swaps one card for another out of the deck, for good.

The first cards are on loan. With the first win a place's hand is its own, but
until then whoever wins may take any card of it, and leaves theirs there. Without
that, ten places would hold the whole deck and nobody could get any further. The
ones after the tenth have no cards. When one of them wins, it takes those of the
last to come that hasn't won.

A place can have one photo too, out of Google Photos: small, for whoever is asked to a
night there, until that is over (Lipis, 2026-12-30). It says whether it has a fireplace,
because the crew likes them: then the light of the fire is on its felt. It says whether there
are kids at home, and never a word more about them. And it says whether it has a balcony and
which part of New York it is in (poker_turf.py). All of it is in the drawing of its house
(poker_home.py).

The cards are in poker_hands.py, the pages in control/poker_house.py.
"""

from collections import namedtuple
import copy
from datetime import datetime
import random
import uuid

from google.appengine.ext import ndb

import clubs
import house_rules
import model
import poker_hands
import poker_stats
import poker_store
import poker_turf

# What of a place somebody says with their taps, and whose turf that makes it. The rest is
# its cards.
SAID = ('rules', 'fire', 'balcony', 'kids', 'area', 'gang', *dict(house_rules.SUPPLIES))
# The sizes of its photo: to look at, and for the pages.
PHOTO_SIZES = ('full', 'small')
SMALL = 480  # pixels
# What a swap can stumble on.
NO_SWAP = 'no-swap'
NOT_HELD = 'not-held'
TAKEN = 'taken'


class House(
  namedtuple(
    'House',
    'user name rules supplies fire balcony kids area gang cards hand owns waiting photo number',
  )
):
  """cards are in order, and hand is their name; both empty until it is dealt. owns:
  the cards are its own and not on loan. waiting: the ids of the nights whose swap it
  hasn't used. fire, balcony, kids: whether it has any. area: its part of the city, and gang:
  whose turf it is there (poker_turf.py), '' until the place is set up. photo: the version
  of its photo, '' without one. number: its place in the table, None without a hand."""

  @property
  def laid(self):
    """(its rules that are on the five cards, the ones around the table)."""
    return house_rules.laid(self.rules)

  @property
  def unsaid(self):
    """Whether its owner hasn't said yet all that it covers."""
    return any(supply.has is None for supply in self.supplies)

  @property
  def quiet(self):
    """Its rule with the hour that it has to be quiet from, None without one."""
    return next((rule for rule in self.rules if rule.key in house_rules.QUIET), None)


###############################################################################
# Reading them
###############################################################################
def _key():
  return ndb.Key(model.PokerHouses, 'poker')


def _saved():
  houses_db = _key().get()
  return (houses_db and houses_db.houses) or {}


def _users(houses):
  """{member id: User} of the places that still have somebody in the club."""
  user_dbs = ndb.get_multi([ndb.Key(model.User, int(user_id)) for user_id in houses])
  return {str(db.key.id()): db for db in user_dbs if db and poker_store.can_host(db)}


def _waiting(house):
  return house.get('won', [])[len(house.get('swaps', [])) :]


def _turfs(houses):
  """{member id: (its area, the gang it has had there, or None)} of the places that are set
  up."""
  return {
    int(user_id): (poker_turf.area_of(int(user_id), house.get('area')), house.get('gang'))
    for user_id, house in houses.items()
  }


def gang_in(user_db, area):
  """Whose turf a member's place is, or would be, in a part of the city."""
  user_id, turfs = user_db.key.id(), _turfs(_saved())
  _area, gang = turfs.get(user_id, (None, None))
  return poker_turf.gangs({**turfs, user_id: (area, gang)})[user_id]


def _view(user_db, houses, number=None):
  user_id = user_db.key.id()
  house = houses.get(str(user_id)) or {}
  cards = poker_hands.in_order(house['cards']) if house.get('cards') else []
  rules = house_rules.rules(house)
  area = poker_turf.area_of(user_id, house.get('area'))
  return House(
    user=user_db,
    name=poker_store.own_place(user_db.key),
    rules=rules,
    supplies=house_rules.supplies(house),
    fire=bool(house.get('fire')),
    # Whoever smokes on the balcony has one.
    balcony=bool(house.get('balcony')) or any(rule.key == 'smoke-out' for rule in rules),
    # It was a rule once.
    kids=house.get('kids', 'noise-kids' in house.get('rules', [])),
    area=area,
    gang=gang_in(user_db, area) if str(user_id) in houses else '',
    cards=cards,
    hand=poker_hands.name(cards) if cards else '',
    owns=bool(house.get('won')),
    waiting=_waiting(house),
    photo=house.get('photo', ''),
    number=number,
  )


def everyone():
  """Every place that is set up, the best hand first. Between two that are worth
  the same, whoever got there first. Those with no cards are last, by name."""
  houses = _saved()
  user_dbs = _users(houses)

  def order(user_id):
    house = houses[user_id]
    if not house.get('cards'):
      return 1, 0, (), poker_store.own_place(user_dbs[user_id].key).lower()
    kind, ranks = poker_hands.worth(house['cards'])
    return 0, -kind, tuple(-rank for rank in ranks), house['since']

  return [
    _view(user_dbs[user_id], houses, place if houses[user_id].get('cards') else None)
    for place, user_id in enumerate(sorted(user_dbs, key=order), start=1)
  ]


def of(user_db):
  """A member's own place, set up or not."""
  return _view(user_db, _saved())


def at_home(key, user_ids):
  """{member id: what they have at their own place of one of the three}."""
  houses, at = _saved(), [one for one, _name in house_rules.SUPPLIES].index(key)
  return {user_id: house_rules.supplies(houses.get(str(user_id)))[at] for user_id in user_ids}


def missing(after=None):
  """The members whose place isn't set up yet, in the club's own order. `after` one of
  them: whoever comes next, and round to the ones before."""
  houses = _saved()
  user_dbs = clubs.member_order(poker_store.members(), clubs.POKER)
  at = next((n for n, db in enumerate(user_dbs) if db.key == after), None)
  if at is not None:
    user_dbs = user_dbs[at + 1 :] + user_dbs[:at]
  return [db for db in user_dbs if str(db.key.id()) not in houses]


def said(user_db):
  """What holds in a member's place as it is saved, to put_back() after a change. None
  when it isn't set up."""
  house = _saved().get(str(user_db.key.id()))
  return house and {key: house[key] for key in SAID if key in house}


def form_of(user_db):
  """Which form had the last word on a member's place, None before the first one. A form
  that was opened before that shows what isn't true any more."""
  return _saved().get(str(user_db.key.id()), {}).get('form')


def swap_of(user_db, night_id):
  """What the win of a night became: (the card that went, the one that came), or None."""
  house = _saved().get(str(user_db.key.id())) or {}
  used = dict(zip(house.get('won', []), house.get('swaps', []), strict=False))
  return tuple(used[night_id][:2]) if night_id in used else None


def _host(night_db):
  host_db = night_db.user_key.get() if night_db.user_key else None
  return host_db if poker_store.can_host(host_db) else None


def _home(night_db):
  """Who lives where a night is, None when it is nobody's place. A night keeps only
  the name of where it is; its host's own comes first."""
  name = poker_store.place_name(night_db)
  if not name:
    return None
  host_db = _host(night_db)
  if host_db and poker_store.own_place(host_db.key) == name:
    return host_db
  return next((db for db in poker_store.members() if poker_store.own_place(db.key) == name), None)


def at(night_db):
  """The place a night is at, or None."""
  user_db = _home(night_db)
  return of(user_db) if user_db else None


def lives_there(user_db, night_db):
  """Whether a night is at this member's own place."""
  home_db = _home(night_db) if user_db else None
  return bool(home_db and home_db.key == user_db.key)


###############################################################################
# Changing them
###############################################################################
def _change(step):
  """Runs step() on all the places as they are in the datastore now, and saves
  them unless it returns None. Whoever left the club gives their cards back
  first, and in the end everybody has their turf for good."""
  saved = _saved()
  gone = set(saved) - set(_users(saved))

  def save():
    houses_db = _key().get(use_cache=False) or model.PokerHouses(key=_key())
    houses = copy.deepcopy(houses_db.houses)
    for user_id in gone & set(houses):
      for name in ('cards', 'since', 'won', 'swaps'):
        houses[user_id].pop(name, None)
    done = step(houses)
    if done is not None:
      for user_id, gang in poker_turf.gangs(_turfs(houses)).items():
        houses[str(user_id)]['gang'] = gang
      houses_db.houses = houses
      houses_db.put()
    return done

  return ndb.transaction(save)


def _on_loan(houses):
  """The places with cards that aren't their own yet."""
  return [house for house in houses.values() if house.get('cards') and not house.get('won')]


def _deal(house, houses, now, rng):
  """Its first five cards, if it has none and there are five left. Returns whether
  it got them."""
  held = {card for one in houses.values() for card in one.get('cards', [])}
  left = [card for card in poker_hands.DECK if card not in held]
  cards = None if house.get('cards') else poker_hands.weak(left, rng)
  if cards:
    house.update(cards=cards, since=now.isoformat())
  return bool(cards)


def new_form():
  return uuid.uuid4().hex[:12]


def save(user_db, rules=None, has=None, now=None, rng=random, form=None, **more):
  """What holds in a member's place, what it has for the game, as house_rules.covered() says
  it, and with their names the rest of SAID: `fire`, `balcony`, `kids` and the key of its
  `area`. What isn't there, or is None, stays as it was. `form` is the one that says it, for
  form_of(). Returns whether it was dealt its first hand with that."""
  user_id = str(user_db.key.id())

  def step(houses):
    house = houses.setdefault(user_id, {})
    if rules is not None:
      house['rules'] = house_rules.clean(rules)
    said = {**(has or {}), **more, 'form': form or new_form()}
    house.update((key, value) for key, value in said.items() if value is not None)
    return _deal(house, houses, now or datetime.utcnow(), rng)

  dealt = _change(step)
  _show(user_db)
  return dealt


def put_back(user_db, was, form=None):
  """The Undo of a save(): `was` is what said() was before it. A place that wasn't set up
  goes away and gives its cards back, unless it won with them in the meantime or got a
  photo."""
  user_id = str(user_db.key.id())

  def step(houses):
    house = houses.get(user_id, {})
    if was is None and not house.get('won') and not house.get('photo'):
      houses.pop(user_id, None)
      return True
    for key in SAID:
      house.pop(key, None)
    houses[user_id] = {**house, **(was or {}), 'form': form or new_form()}
    return True

  _change(step)
  _show(user_db)


def _image_keys(version):
  return [ndb.Key(model.PokerHouseImage, '%s-%s' % (version, size)) for size in PHOTO_SIZES]


def save_photo(user_db, images, now=None, rng=random):
  """The photo of a member's place, instead of the one before. images: the JPEGs of
  PHOTO_SIZES. Returns whether the place was dealt its first hand with that."""
  user_id, version = str(user_db.key.id()), uuid.uuid4().hex
  # The images first: a photo that is there can always be shown.
  ndb.put_multi(
    [model.PokerHouseImage(key=key, data=data) for key, data in zip(_image_keys(version), images)]
  )
  before = []

  def step(houses):
    house = houses.setdefault(user_id, {})
    before[:] = [house.get('photo')]
    house['photo'] = version
    return _deal(house, houses, now or datetime.utcnow(), rng)

  dealt = _change(step)
  _delete_images(before)
  _show(user_db)
  return dealt


def delete_photo(user_db):
  before = []

  def step(houses):
    before[:] = [houses.get(str(user_db.key.id()), {}).pop('photo', None)]
    return True

  _change(step)
  _delete_images(before)
  _show(user_db)


def image(version, size):
  """The JPEG of a photo in one of PHOTO_SIZES, or None."""
  image_db = model.PokerHouseImage.get_by_id('%s-%s' % (version, size))
  return image_db and image_db.data


def _delete_images(versions):
  ndb.delete_multi([key for version in versions if version for key in _image_keys(version)])


def _show(user_db):
  """Whoever has the page of a night there open sees the change."""
  for night_db in poker_store.upcoming():
    if night_db.status == 'open' and lives_there(user_db, night_db):
      poker_store.save_change(night_db.key, lambda _night_db: None)


def forget(user_ids, kept=None):
  """These members are on their way out. If they are going to be part of another one,
  `kept`, their place goes there, unless there is one already."""
  user_ids = [str(user_id) for user_id in user_ids]
  photos = []

  def step(houses):
    photos.clear()
    for user_id in user_ids:
      house = houses.pop(user_id, None)
      if house and kept and str(kept) not in houses:
        houses[str(kept)] = house
      elif house:
        photos.append(house.get('photo'))
    return True

  if set(user_ids) & set(_saved()):
    _change(step)
    _delete_images(photos)


def owner(night_db):
  """Who plays the hand against Gus once a night is over: whoever lives where it
  was, or its host when that is nobody's place. None when it wasn't really
  played: a demo, a rehearsal, or not even two with money in it."""
  if night_db.status != 'closed' or night_db.demo or night_db.rehearsal:
    return None
  if len(poker_stats.money_of(night_db)) < 2:
    return None
  return _home(night_db) or _host(night_db)


def won(night_db, now=None, rng=random):
  """They beat Gus: their place may swap a card. One for each night, whoever asks
  again. Returns whether it is theirs now."""
  user_db = owner(night_db)
  if not user_db:
    return False
  user_id, night_id = str(user_db.key.id()), night_db.key.id()

  def step(houses):
    if any(night_id in house.get('won', []) for house in houses.values()):
      return None
    house = houses.setdefault(user_id, {})
    house['won'] = [*house.get('won', []), night_id]
    at = now or datetime.utcnow()
    if not house.get('cards') and not _deal(house, houses, at, rng) and _on_loan(houses):
      last = max(_on_loan(houses), key=lambda one: one['since'])
      house.update(cards=last.pop('cards'), since=at.isoformat())
      del last['since']
    return True

  return bool(_change(step))


def swap(user_db, out, card, now=None):
  """One of their cards goes and the one they picked comes, out of the deck or from
  a place that has it on loan, which gets theirs. Returns what stopped it, or None."""
  user_id = str(user_db.key.id())
  stopped = []

  def step(houses):
    house = houses.get(user_id, {})
    owned = {one for other in houses.values() if other.get('won') for one in other.get('cards', [])}
    stopped.clear()
    if not house.get('cards') or not _waiting(house):
      stopped.append(NO_SWAP)
    elif out not in house['cards']:
      stopped.append(NOT_HELD)
    elif card not in poker_hands.DECK or card in owned:
      stopped.append(TAKEN)
    if stopped:
      return None
    for other in _on_loan(houses):
      if card in other['cards']:
        other['cards'] = poker_hands.swapped(other['cards'], card, out)
    at = (now or datetime.utcnow()).isoformat()
    house['cards'] = poker_hands.swapped(house['cards'], out, card)
    house['since'] = at
    house['swaps'] = [*house.get('swaps', []), [out, card, at]]
    return True

  _change(step)
  return stopped[0] if stopped else None
