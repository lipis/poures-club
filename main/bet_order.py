"""The order of a bet's dinner and its bill (bets.py), with nothing of App Engine in it.

Nobody orders (Lipis, 2026-12-28: "We just say our preferences, and the agent is covering,
taking care of that stuff"):

1. The food is the dinner of the restaurant for as many as come (bet_places.py). It grows
   and shrinks with them.
2. Everybody at the table, the two of the bet too, says what they drink, one of DRINKS.
   Until they do it's the one with no alcohol, so that all of it is ready when the dinner
   starts. From then on they add one more, of any of them, or take one back.
3. The two can change the dishes, and add what isn't on the list by its name and price.
4. The waiter gets all of it with no prices. What comes once the dinner has started is on a
   ticket of its own with the time on it, so that nothing comes twice.
5. At the end one of the two types one number, the waiter's bill. The food is split evenly,
   and everybody has their own drinks. The guests pay whole euros and the two the rest of
   it: whoever lost pays that for both, up to LIMIT, and whoever won what is over.
6. Whoever lost also leaves the tip, one of TIPS and their pick, with as much more as makes
   the total a multiple of ROUND.

Nothing is saved but the changes: {'who': the id of whoever drinks it, or TWO for a dish,
'what', 'n': how many more or fewer, 'at': when, in UTC, and 'price': only of what isn't on
the list}."""

import collections
from datetime import datetime
from datetime import timedelta

import bet_places
from bet_places import DRINKS
from bet_places import LIMIT
from bet_places import NONE

TWO = 'two'  # who, for the dishes: they are for the whole table
TIPS = (10, 20, 30)  # % of the bill
ROUND = 5  # euros
MOST = 30  # of one thing
DEAREST = 999  # euros, for one of something that isn't on the list
LONGEST = 40  # letters of its name
TICKET = timedelta(minutes=2)  # for so long whatever else they want goes on the same one
TIME = '%Y-%m-%dT%H:%M'

# people: {the id of everybody who comes: since when}, the two of the bet first, whose since
# is None. changes: everybody's (model.BetDinner). start: when the dinner is, if they know.
Order = collections.namedtuple('Order', 'place people changes start', defaults=(None,))
Line = collections.namedtuple('Line', 'many what price')
Drink = collections.namedtuple('Drink', 'many kind what price')


###############################################################################
# What is on it
###############################################################################
def _at(change):
  return datetime.strptime(change['at'], TIME)


def _more(order, what):
  """How many more or fewer of a dish the two want."""
  return sum(
    change['n'] for change in order.changes if (change['who'], change['what']) == (TWO, what)
  )


def _others(order):
  """What the two added that isn't on the list, while there is any of it."""
  prices = {
    change['what']: change['price']
    for change in order.changes
    if change['who'] == TWO and 'price' in change
  }
  lines = [Line(_more(order, what), what, price) for what, price in prices.items()]
  return [line for line in lines if line.many > 0]


def dishes(order):
  """[Line] of the food of the whole table, and whatever else the two added. Whoever came once
  the dinner had started adds one for themselves: the rest are eating theirs."""
  late = [since for since in order.people.values() if order.start and since and since > order.start]
  rows = bet_places.food_for(order.place, len(order.people) - len(late), len(late))
  lines = [Line(max(many + _more(order, what), 0), what, price) for many, what, price in rows]
  return lines + _others(order)


def drinks(order, who):
  """[Drink] of each of DRINKS, with how many somebody has."""
  said = _drinks_of(order.changes, who)
  many = {
    kind: sum(change['n'] for change in said if change['what'] == kind)
    if said
    else int(kind == NONE)
    for kind in DRINKS
  }
  has = bet_places.drinks(order.place)
  return [Drink(max(many[kind], 0), kind, *has[kind]) for kind in DRINKS]


def glass(order, who):
  """The one of DRINKS that is in front of them: the last that they said, None until then."""
  has = {drink.kind for drink in drinks(order, who) if drink.many}
  said = [change['what'] for change in _drinks_of(order.changes, who) if change['n'] > 0]
  return next((kind for kind in reversed(said) if kind in has), None)


def whole(order):
  """[Line] of all of it together: the dishes, and then what they drink."""
  many = collections.Counter()
  for who in order.people:
    for drink in drinks(order, who):
      many[Line(0, drink.what, drink.price)] += drink.many
  lines = dishes(order) + [line._replace(many=n) for line, n in many.items()]
  return [line for line in lines if line.many]


def total(order):
  """About how much it costs, in euros."""
  return _cost(whole(order))


def _cost(lines):
  return sum(line.many * line.price for line in lines)


###############################################################################
# Changing it
###############################################################################
def _drinks_of(changes, who):
  return [change for change in changes if change['who'] == who and change['what'] in DRINKS]


def pick(changes, who, kind, now):
  """The changes once that is what somebody drinks and nothing else, or None when they had
  said it already. It's the one question that everybody is asked, before the dinner."""
  said = _drinks_of(changes, who)
  if [(change['what'], change['n']) for change in said] == [(kind, 1)]:
    return None
  rest = [change for change in changes if change not in said]
  return [*rest, {'who': who, 'what': kind, 'n': 1, 'at': now.strftime(TIME)}]


def one_each(changes):
  """The changes when the dinner is on another day: everybody starts with one glass again, of
  what they had last."""
  last, rest = {}, []
  for change in changes:
    if change['who'] == TWO or change['what'] not in DRINKS:
      rest.append(change)
    elif change['n'] > 0:
      last[change['who']] = dict(change, n=1)
  return rest + list(last.values())


def lines_of(order, who):
  """{what: how many} of whatever one person can change, or the two for the table."""
  if who == TWO:
    return {line.what: line.many for line in dishes(order)}
  return {drink.kind: drink.many for drink in drinks(order, who)}


def put(order, who, what, many, now):
  """The changes once there are so many of something, or None when that can't be."""
  has = lines_of(order, who) if who == TWO or who in order.people else {}
  if what not in has or not 0 <= many <= MOST:
    return None
  changes = order.changes
  if who != TWO and not _drinks_of(changes, who):
    # What they have without having said anything is written down before it changes.
    since = min(order.people[who] or order.start or now, now)
    changes = [*changes, {'who': who, 'what': NONE, 'n': 1, 'at': since.strftime(TIME)}]
  return _change(changes, who, what, many - has[what], now)


def add(order, name, price, now):
  """The changes with one of something by its name, which may be on the list after all."""
  name = ' '.join(name.split())[:LONGEST].strip()
  if not name or not 0 < price <= DEAREST:
    return None
  for line in dishes(order):
    if line.what.casefold() == name.casefold():
      return put(order, TWO, line.what, line.many + 1, now)
  return _change(order.changes, TWO, name, 1, now, price=price)


def _change(changes, who, what, n, now, **new):
  """The changes with one more. What they change again right away is still the same one, from
  when they first did. A dish that is as it was leaves nothing behind, but no drink at all is
  something that somebody said."""
  changes = [dict(change) for change in changes]
  same = [change for change in changes if (change['who'], change['what']) == (who, what)]
  if same and now - _at(same[-1]) < TICKET:
    same[-1].update(n=same[-1]['n'] + n, **new)
  else:
    changes.append({'who': who, 'what': what, 'n': n, 'at': now.strftime(TIME), **new})
  return [change for change in changes if change['n'] or change['who'] != TWO]


###############################################################################
# For the waiter
###############################################################################
def _as_of(order, moment):
  """The order as it was at that moment, for the ones who come."""
  return order._replace(
    people={who: since for who, since in order.people.items() if not since or since <= moment},
    changes=[change for change in order.changes if _at(change) <= moment],
  )


def tickets(order):
  """[(since when, [(how many, what)])], the newest first. The last one is the dinner as it
  was when it started, with None for when. Something that they don't want any more comes off
  the newest ticket that has it."""
  counted = lambda some: collections.Counter({line.what: line.many for line in whole(some)})
  moments = [_at(change) for change in order.changes] + [at for at in order.people.values() if at]
  late = sorted({at for at in moments if order.start and at > order.start})
  before = counted(_as_of(order, order.start) if late else order)
  found = [(None, collections.Counter(before))]
  for moment in late:
    after = counted(_as_of(order, moment))
    new, gone = after - before, before - after
    if new:
      since = found[-1][0]
      if not since or moment - since >= TICKET:
        found.append((moment, collections.Counter()))
      found[-1][1].update(new)
    for what, n in gone.items():
      for _when, many in reversed(found):
        fewer = min(n, many[what])
        many[what] -= fewer
        n -= fewer
    before = after
  return [
    (when, [(n, what) for what, n in many.items() if n > 0])
    for when, many in reversed(found)
    if any(n > 0 for n in many.values())
  ]


###############################################################################
# Who pays what
###############################################################################
def plate(order):
  """About how much the food is for each, in euros."""
  return _cost(dishes(order)) / len(order.people)


def parts(order):
  """{the id of everybody: about how much they had, in euros}."""
  food = plate(order)
  return {who: food + _cost(drinks(order, who)) for who in order.people}


def pays(order, cents):
  """Who pays what of a bill, in cents: (whoever lost, {the id of a guest: theirs}, whoever
  won)."""
  had = parts(order)
  everything = sum(had.values())
  if not everything:  # nothing is left on the order
    had, everything = dict.fromkeys(had, 1), len(had)
  left, theirs = cents, {}
  for guest_id in list(order.people)[2:]:
    theirs[guest_id] = min(round(cents * had[guest_id] / everything / 100) * 100, left)
    left -= theirs[guest_id]
  lost = min(left, LIMIT * 100)
  return lost, theirs, left - lost


def with_tip(cents, percent):
  """A bill and its tip together, in cents."""
  step = ROUND * 100
  return -(-cents * (100 + percent) // (100 * step)) * step
