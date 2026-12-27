"""The order of a bet's dinner and its bill (bets.py), with nothing of App Engine in it.

It starts as the dinner that bet_places.py has for so many people. From there (Lipis,
2026-12-27: "the order should change", "calculate the rest"):

1. Every guest picks what they drink, and only that. Until they do, they have the drink
   that the dinner of the restaurant comes with.
2. The two of the bet change the dishes and their own drinks, before the dinner and during
   it, and add what isn't on the list by its name and price.
3. The waiter gets all of it with no prices. What is added once the dinner has started is
   on a ticket of its own with the time on it, so that nothing comes twice.
4. At the end one of the two types one number, the waiter's bill. Everybody pays as much of
   it as they had: a part of the food each, and their own drinks. The guests pay whole euros
   and the two the rest of it. Whoever lost pays that for both, up to LIMIT, and whoever
   won what is over.
5. Whoever won also leaves the tip, one of TIPS and their pick, with as much more as makes
   the total a multiple of ROUND.

Nothing is saved but the changes: {'who': TWO or the id of a guest, 'what', 'n': how many
more or fewer, 'at': when, in UTC, and 'price': only of what isn't on the list}."""

import collections
from datetime import datetime
from datetime import timedelta

from bet_places import LIMIT

TWO = 'two'  # who, for the two of the bet
TIPS = (10, 20, 30)  # % of the bill
ROUND = 5  # euros
MOST = 30  # of one thing, for one of them
DEAREST = 999  # euros, for one of something that isn't on the list
LONGEST = 40  # letters of its name
TICKET = timedelta(minutes=2)  # what is added within it goes on the same ticket
TIME = '%Y-%m-%dT%H:%M'

# guests: the ids of the ones who come. changes: everybody's (model.BetDinner).
Order = collections.namedtuple('Order', 'place guests changes')
Line = collections.namedtuple('Line', 'many what price')


###############################################################################
# What is on it
###############################################################################
def _more(order, who, what):
  return sum(
    change['n'] for change in order.changes if (change['who'], change['what']) == (who, what)
  )


def _others(order, who):
  """What they added that isn't on the list, while there is any of it."""
  prices = {
    change['what']: change['price']
    for change in order.changes
    if change['who'] == who and 'price' in change
  }
  lines = [Line(_more(order, who, what), what, price) for what, price in prices.items()]
  return [line for line in lines if line.many > 0]


def drinks(order, who):
  """[Line] of everything there is to drink, with how many a guest has, or the two."""
  starts = {what: (two, more)[who != TWO] for two, more, what, _price in order.place.order}
  lines = [
    Line(max(starts.get(what, 0) + _more(order, who, what), 0), what, price)
    for what, price in order.place.drinks
  ]
  return lines if who == TWO else lines + _others(order, who)


def _food(place):
  """[(for the two, more for every guest, what, the price of one)] without the drinks."""
  drinks_of = dict(place.drinks)
  return [row for row in place.order if row[2] not in drinks_of]


def dishes(order):
  """[Line] of the food of the whole table, and whatever else the two added."""
  lines = [
    Line(max(two + more * len(order.guests) + _more(order, TWO, what), 0), what, price)
    for two, more, what, price in _food(order.place)
  ]
  return lines + _others(order, TWO)


def whole(order):
  """[Line] of all of it together, in the order of the dinner of the restaurant."""
  lines = dishes(order)
  for who in (TWO, *order.guests):
    lines += drinks(order, who)
  many = collections.Counter()
  for line in lines:
    many[line.what] += line.many
  prices = {line.what: line.price for line in lines}
  menu = [what for _two, _more, what, _price in order.place.order]
  names = [what for what in menu if what in prices]
  names += [what for what in prices if what not in menu]
  return [Line(many[what], what, prices[what]) for what in names if many[what]]


def total(order):
  """About how much it costs, in euros."""
  return _cost(whole(order))


def _cost(lines):
  return sum(line.many * line.price for line in lines)


###############################################################################
# Changing it
###############################################################################
def _at(change):
  return datetime.strptime(change['at'], TIME)


def _change(order, who, what, n, now, **new):
  """The changes with one more. What they change again right away is still the same one."""
  changes = [dict(change) for change in order.changes]
  same = [change for change in changes if (change['who'], change['what']) == (who, what)]
  if same and now - _at(same[-1]) < TICKET:
    same[-1].update(n=same[-1]['n'] + n, at=now.strftime(TIME), **new)
  else:
    changes.append({'who': who, 'what': what, 'n': n, 'at': now.strftime(TIME), **new})
  return [change for change in changes if change['n']]


def lines_of(order, who):
  """What a guest can change, or the two."""
  return dishes(order) + drinks(order, TWO) if who == TWO else drinks(order, who)


def put(order, who, what, many, now):
  """The changes once there are so many of something, or None when that can't be."""
  line = next((line for line in lines_of(order, who) if line.what == what), None)
  if not line or not 0 <= many <= MOST:
    return None
  return _change(order, who, what, many - line.many, now)


def add(order, who, name, price, now):
  """The changes with one of something by its name, which may be on the list after all."""
  name = ' '.join(name.split())[:LONGEST].strip()
  if not name or not 0 < price <= DEAREST:
    return None
  for line in lines_of(order, who):
    if line.what.casefold() == name.casefold():
      return put(order, who, line.what, line.many + 1, now)
  return _change(order, who, name, 1, now, price=price)


###############################################################################
# For the waiter
###############################################################################
def tickets(order, start=None):
  """[(when, [(how many, what)])], the newest first. The last one is the dinner as it was
  when it started, with None for when. Something that they don't want any more comes off
  the newest ticket that has it."""
  there = [change for change in order.changes if change['who'] in (TWO, *order.guests)]
  late = [change for change in there if start and _at(change) >= start]
  early = [change for change in there if not start or _at(change) < start]
  first = {line.what: line.many for line in whole(order._replace(changes=early))}
  found = [(None, collections.Counter(first))]
  for change in sorted(late, key=_at):
    when, what, n = _at(change), change['what'], change['n']
    if n > 0:
      last = found[-1][0]
      if last and when - last < TICKET:
        found[-1] = when, found[-1][1]
      else:
        found.append((when, collections.Counter()))
      found[-1][1][what] += n
      continue
    for _when, many in reversed(found):
      fewer = min(-n, many[what])
      many[what] -= fewer
      n += fewer
  return [
    (when, [(n, what) for what, n in many.items() if n > 0])
    for when, many in reversed(found)
    if any(n > 0 for n in many.values())
  ]


###############################################################################
# Who pays what
###############################################################################
def parts(order):
  """About how much each had, in euros: (the two, {the id of a guest: theirs}). A dish that
  the two add or take off is for everybody, so what the food costs is split as it was."""
  food = _food(order.place)
  two = sum(two * price for two, _more, _what, price in food)
  guest = sum(more * price for _two, more, _what, price in food)
  times = _cost(dishes(order)) / (two + guest * len(order.guests))
  return (
    two * times + _cost(drinks(order, TWO)),
    {guest_id: guest * times + _cost(drinks(order, guest_id)) for guest_id in order.guests},
  )


def pays(order, cents):
  """Who pays what of a bill, in cents: (whoever lost, {the id of a guest: theirs}, whoever
  won)."""
  two, guests = parts(order)
  if not two + sum(guests.values()):  # nothing is left on the order
    two, guests = 2, dict.fromkeys(guests, 1)
  everything, left, theirs = two + sum(guests.values()), cents, {}
  for guest_id, part in guests.items():
    theirs[guest_id] = min(round(cents * part / everything / 100) * 100, left)
    left -= theirs[guest_id]
  lost = min(left, LIMIT * 100)
  return lost, theirs, left - lost


def with_tip(cents, percent):
  """A bill and its tip together, in cents."""
  step = ROUND * 100
  return -(-cents * (100 + percent) // (100 * step)) * step
