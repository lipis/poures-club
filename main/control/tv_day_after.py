"""The day after a big night of the Poker club on Poures TV (2027-01-01: "all the news will
be about the Poures Poker Night", "who was there, who was missing, when they left, how many stayed
until the end"): who came and when, who went home first, who put the light out and who was missed.

1. It is there from the moment that the night closes until midnight, and nobody has to take it down
   (poker_store.just_over()). On that day it is on after every second show, in the place of the news
   (tv_guide.PAPER), and three of every four ads are about it.
2. These are names of ours, so it is for the Poker club and the admins (poker_store.hears_after()).
   The rest of us and a visitor hear nothing of it, and nobody hears where it was.
3. Whoever had an invitation, or sat at that table, hears all of it, with the money (the same
   day: "if you're part of the invitation, show everything", "for 3 days in a row"): the best three,
   the biggest win, the biggest loss and now and then something else of the night (MONEY). On the
   second and the third day only these are left, as ads among the others.
4. Whoever was missing is anybody of the club who didn't sit down. Whether they had an invitation,
   and what they said to it, stays between them and the host.
5. The hours are those of the taps of the table. When nobody wrote down the end (the night closed by
   itself), it has no hour, and then nobody knows who won either, so there are no MONEY ads.

The pictures are in tv/day_after.html and the looks in tv-day-after.css."""

import collections
from datetime import timedelta
import random

import flask

import clubs
from i18n import gettext as _
from i18n import plural
import model
from once import once
import poker
import poker_stats
import poker_store

from .tv_reunion import clock
from .tv_shows import face
from .tv_shows import from_spot
from .tv_shows import name_of
from .tv_shows import show
from .tv_spots import MINE
from .tv_spots import NIGHT
from .tv_spots import spot

TOGETHER = timedelta(minutes=15)  # whoever did the same within so long did it together
LINES = 6  # on the board

# face: the address of their picture, or '' for a guest without an account. came, left: in UTC.
# left is None for whoever was there when nobody wrote anything down any more.
Guest = collections.namedtuple('Guest', 'name face came left')
# year: the one in its name. is_first: there was none before it. people: whoever sat down, in that
# order. last: those who stayed until the end. gone: the others, the first one to leave first.
# missing: the rest of the club. ended: when it was over, as everybody here reads it, or ''.
# days: how many have passed since. money: a Money, or None when nobody knows.
Night = collections.namedtuple(
  'Night', 'year ref is_first people last gone missing ended days money'
)
# rows: [(a Guest, the cents that they are up or down)], the best one first. pot: all the cents
# that went in. buys: {a Guest's name: how many times they put some in}. seconds: how long it was.
Money = collections.namedtuple('Money', 'rows pot buys seconds')


def last_night(viewer):
  """The night that the whole day is about, for whoever may hear of it, or None."""
  night = told() if viewer.hears_after else None
  return night if night and not night.days else None


def with_money(viewer):
  """The same for whoever hears all of it, on each of the days. None when nobody knows."""
  night = told() if viewer.hears_after == poker_store.ALL_OF_IT else None
  return night if night and night.money else None


@once
def told():
  night_db = poker_store.just_over()
  found = people_of(night_db) if night_db else {}
  if not found:
    return None
  people = sorted(found.values(), key=lambda one: one.came)
  ends = [one.left for one in people if one.left]
  over = max(ends) if len(ends) == len(people) else None
  last = [one for one in people if not one.left or (over and over - one.left <= TOGETHER)]
  sat = {player['user'] for player in night_db.players if player['id'] in hours_of(night_db)}
  missing = [db for db in poker_store.members() if db.key.id() not in sat]
  return Night(
    night_db.year,
    night_db.ref,
    not model.PokerNight.get_by_id(night_db.key.id() - 1),
    people,
    last,
    sorted((one for one in people if one not in last), key=lambda one: one.left),
    [
      Guest(name_of(db), face(db), None, None)
      for db in sorted(missing, key=lambda db: name_of(db).lower())
    ],
    clock(over) if over else '',
    poker_store.days_over(night_db),
    money_of(night_db, found) if over else None,
  )


def money_of(night_db, people):
  lines = [
    (people[player['id']], line)
    for player, line in poker.results(night_db.players, night_db.actions)
    if player['id'] in people
  ]
  return Money(
    [(one, line['net']) for one, line in lines],
    poker_store.money_in(night_db),
    {one.name: line['buys'] for one, line in lines},
    poker_stats.seconds(night_db),
  )


def hours_of(night_db):
  """{player id: [when they first sat down, when they went home for good]} of whoever played."""
  found = {}
  for action in poker.live(night_db.actions):
    at, is_out = poker.parse_time(action['at']), action['kind'] == poker.OUT
    came = found.setdefault(action['player'], [at, None])
    came[1] = at if is_out and not action.get('auto') else None
  return found


def people_of(night_db):
  """{player id: a Guest} of whoever sat down and is still on the site."""
  hours, user_dbs = hours_of(night_db), poker_store.user_dbs(night_db)
  found = {}
  for player in night_db.players:
    user_db = user_dbs.get(player['user'])
    if player['id'] not in hours or (player['user'] and not user_db):
      continue
    name = name_of(user_db) if user_db else player['name']
    found[player['id']] = Guest(name, face(user_db) if user_db else '', *hours[player['id']])
  return found


def names(people):
  return ', '.join(one.name for one in people)


def board(people, at):
  """[(the hour, the names)], with whoever came or left together in one line. at: which hour of
  theirs. Of more than fit the ones that are nearest to each other share a line."""
  rows = []
  for one in people:
    when = getattr(one, at)
    if rows and when - rows[-1][0] <= TOGETHER:
      rows[-1][1].append(one)
    else:
      rows.append((when, [one]))
  while len(rows) > LINES:
    n = min(range(1, len(rows)), key=lambda n: rows[n][0] - rows[n - 1][0])
    rows[n - 1][1].extend(rows.pop(n)[1])
  return [(clock(when), names(some)) for when, some in rows]


def about(night, why, news, **shown):
  return dict(
    near=MINE if night.days else NIGHT,
    url=flask.url_for('poker_night', ref=night.ref),
    why=why,
    news=news,
    night=night,
    **shown,
  )


###############################################################################
# One page for each
###############################################################################
@spot('after_head', clubs.POKER, 'THE DAY AFTER', 'Η επόμενη μέρα', seconds=12)
def after_head(viewer):
  """How it went, in one look."""
  night = last_night(viewer)
  if not night:
    return None
  name = 'PSOP %d' % night.year
  return about(
    night,
    _('Το βλέπεις γιατί σήμερα όλα τα νέα είναι για χθες το βράδυ.'),
    _('Το πρώτο {name} που έγινε ποτέ: μεγάλη επιτυχία. Δεν μας έπιασε κανείς.', name=name)
    if night.is_first
    else _('{name}: μεγάλη επιτυχία. Δεν μας έπιασε κανείς.', name=name),
  )


@spot('after_roll', clubs.POKER, 'THE ROLL CALL', 'Ποιοι ήταν εκεί', seconds=15)
def after_roll(viewer):
  night = last_night(viewer)
  return night and about(
    night,
    _('Το βλέπεις γιατί κάποιος κράτησε παρουσίες.'),
    _('Ήταν εκεί: {names}', names=names(night.people)),
  )


@spot('after_in', clubs.POKER, 'ARRIVALS', 'Πώς μαζεύτηκαν', seconds=14)
def after_in(viewer):
  night = last_night(viewer)
  if not night:
    return None
  rows = board(night.people, 'came')
  return about(
    night,
    _('Το βλέπεις γιατί όλοι είπαν «σε πέντε λεπτά είμαι εκεί».'),
    _('Κάθισαν πρώτα στο τραπέζι: {names}', names=rows[0][1]),
    rows=rows,
  )


@spot('after_out', clubs.POKER, 'DEPARTURES', 'Πότε έφυγαν', seconds=14)
def after_out(viewer):
  """Nothing when they all left together."""
  night = last_night(viewer)
  if not night or not night.gone:
    return None
  rows = board(night.gone, 'left')
  return about(
    night,
    _('Το βλέπεις γιατί κάποιοι είχαν πει «μία ακόμα και φεύγω».'),
    _('Έφυγαν νωρίτερα: {names}', names=names(night.gone)),
    rows=rows,
  )


@spot('after_last', clubs.POKER, 'LAST ONES STANDING', 'Ως το τέλος', seconds=14)
def after_last(viewer):
  night = last_night(viewer)
  if not night:
    return None
  count = len(night.last)
  return about(
    night,
    _('Το βλέπεις γιατί κάποιος πρέπει να σβήσει το φως.'),
    '%s: %s' % (plural(count, 'Έμεινε ως το τέλος', 'Έμειναν ως το τέλος'), names(night.last)),
  )


@spot('after_missed', clubs.POKER, 'MISSED', 'Ποιοι έλειπαν', seconds=14)
def after_missed(viewer):
  night = last_night(viewer)
  if not night or not night.missing:
    return None
  return about(
    night,
    _('Το βλέπεις γιατί ρωτούσαν όλοι πού είναι οι υπόλοιποι.'),
    _('Μας έλειψαν: {names}', names=names(night.missing)),
  )


###############################################################################
# For whoever was invited
###############################################################################
@spot('after_top', clubs.POKER, 'THE TOP THREE', 'Οι τρεις πρώτοι', seconds=14)
def after_top(viewer):
  """Whoever went home with more than they came with, the best three of them."""
  night = with_money(viewer)
  rows = [row for row in night.money.rows if row[1] > 0][:3] if night else []
  return rows and about(
    night,
    _('Το βλέπεις γιατί είχες πρόσκληση. Οι άλλοι βλέπουν μόνο ονόματα.'),
    _(
      'Στην κορυφή: {names}', names=', '.join('%s %s' % (one.name, cash(net)) for one, net in rows)
    ),
    rows=[(one, cash(net)) for one, net in rows],
  )


@spot(
  'after_swing',
  clubs.POKER,
  'UP AND DOWN',
  'Η μεγαλύτερη νίκη και η μεγαλύτερη χασούρα',
  seconds=14,
)
def after_swing(viewer):
  night = with_money(viewer)
  if not night:
    return None
  (best, up), (worst, down) = night.money.rows[0], min(night.money.rows, key=lambda row: row[1])
  if up <= 0 or down >= 0:
    return None
  return about(
    night,
    _('Το βλέπεις γιατί είχες πρόσκληση. Οι άλλοι βλέπουν μόνο ονόματα.'),
    _(
      'Μεγαλύτερη νίκη: {best} {up}. Μεγαλύτερη χασούρα: {worst} {down}',
      best=best.name,
      up=cash(up),
      worst=worst.name,
      down=cash(down),
    ),
    rows=[(best, cash(up)), (worst, cash(down))],
  )


@spot('after_fact', clubs.POKER, 'DID YOU KNOW', 'Τυχαία της βραδιάς', seconds=10)
def after_fact(viewer):
  """One of them, by lot."""
  night = with_money(viewer)
  if not night:
    return None
  big, line, news = random.choice(facts(night))
  return about(night, _('Το βλέπεις γιατί ήσουν στη λίστα.'), news, big=big, line=line)


def facts(night):
  """[(the big letters, what the city says about them, the news)]."""
  money, first = night.money, night.people[0]
  hours, times = poker.time_text(money.seconds), sum(money.buys.values())
  found = [
    (
      hours,
      'HOURS OF POKER. LIGHTS OUT AT %s.' % night.ended,
      _('Διάρκεια της βραδιάς: {hours}', hours=hours),
    ),
    (
      clock(first.came),
      'THE FIRST CHIPS HIT THE TABLE.',
      _('Η πρώτη μοιρασιά: {hour}', hour=clock(first.came)),
    ),
    (
      cash(money.pot, sign=False),
      'WENT ACROSS THE TABLE.',
      _('Όλα τα λεφτά στο τραπέζι: {money}', money=cash(money.pot, sign=False)),
    ),
    (
      str(times),
      'TIMES SOMEBODY REACHED FOR THEIR WALLET.',
      _('Φορές που μπήκαν λεφτά στο τραπέζι: {count}', count=times),
    ),
  ]
  most = max(money.buys.values())
  who = [name for name, count in money.buys.items() if count == most]
  if most > 1 and len(who) == 1:
    found.append(
      (
        who[0],
        'WENT FOR MORE CHIPS THAN ANYBODY: %d TIMES IN.' % most,
        _('Πιο πολλές φορές στο ταμείο: {name} ({count})', name=who[0], count=most),
      )
    )
  return found


def cash(cents, sign=True):
  """'+85 €', as on the page of the night."""
  return '%s €' % poker.euros(cents, sign=sign)


# In the order that they tell it.
NAMES = ('after_head', 'after_in', 'after_roll', 'after_out', 'after_last', 'after_missed')
MONEY = ('after_top', 'after_swing', 'after_fact')


###############################################################################
# All of it together
###############################################################################
@show('after', 'Η επόμενη μέρα', 'THE DAY AFTER', 'suit-spade-fill', is_closed=True)
def day_after(viewer):
  """On the first day. After that there are only the ads."""
  for name in (*NAMES, *MONEY) if last_night(viewer) else ():
    yield from from_spot(name, viewer)
