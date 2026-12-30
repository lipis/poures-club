"""The phones of a family. Those that its good morning rings on (family_morning.py): whose each
of them is, what is going on in every house when it is time, and the ringing itself (push.py).
And those of the uncles, for the ideas of the small ones (family_notes.py).

A phone is saved for whoever was the last to tap the bell on it (model.FamilyDevice), and
apart from those of the members of the club (model.PushSubscription), so that nobody hears
what they haven't asked for. Only what is for one of them alone rings on both (tell()). The
bell and the job are in control/family_morning.py.
"""

from collections import namedtuple
from datetime import timedelta
import itertools
import logging

import flask
from google.appengine.api import memcache
from google.appengine.ext import ndb

import family
import family_midnight
import family_morning
import family_room
from i18n import gettext as _
import model
import panta_rhei
import push

TAG = 'family-morning'
EARLY = timedelta(minutes=5)  # the clock of the job isn't exactly that of the server

# key: what a browser needs to ask for it (push.public_key). day: of the next morning.
# kids: who they hear it for. phones: the ids of those of theirs that ring already. asks:
# nothing rings for the kids yet, so the bell is the first thing on the page.
Bell = namedtuple('Bell', 'key day kids phones asks')
# The same for an uncle or an aunt. asks: nothing of theirs rings yet.
UncleBell = namedtuple('UncleBell', 'key phones asks')
# on_parents: some of them have no account, so it is for the phone of a parent.
Mornings = namedtuple('Mornings', 'key day ones on_parents')
# What it says to one of the small ones, and whether a phone rings for them.
One = namedtuple('One', 'person says rings')


def rings(endpoint):
  """Whether a phone is one of these."""
  return bool(model.FamilyDevice.get_by_id(push.subscription_id(endpoint or '')))


def only_here(user_db, data):
  """Whether a member of the club has turned a phone on for this, and not for their clubs.
  data: its subscription."""
  device = push.read(data)
  if not device or not rings(device['endpoint']):
    return False
  sub_db = model.PushSubscription.get_by_id(device['id'])
  return not sub_db or sub_db.user_key != user_db.key


def awake(people, device_dbs, day):
  """The ids of the small ones that one of the phones rings for."""
  here = {one.db.key: one for one in people}
  whose = {db.person for db in device_dbs} & set(here)
  return {kid.id for key in whose for kid in family.wakes(here[key], people, day)}


def bell(me, people, now):
  """The one that turns it on for whoever is looking, or None: there is nobody that they
  would hear it for."""
  today = panta_rhei.to_local(now).date()
  kids = [] if me.guest else family.wakes(me, people, today)
  if not kids:
    return None
  device_dbs = model.FamilyDevice.query().fetch()
  phones = [db.key.id() for db in device_dbs if db.person == me.db.key]
  # Once is enough: on one of theirs, or for those without an account on that of one parent.
  asks = not {kid.id for kid in kids} & awake(people, device_dbs, today)
  return Bell(push.public_key(), family_morning.next_day(now), kids, phones, asks)


def uncle_bell(me):
  """For the ideas of the small ones. None for a member of the club who hears of it already,
  with the rest of what is theirs."""
  device_dbs = model.FamilyDevice.query(model.FamilyDevice.person == me.db.key)
  phones = [db.key.id() for db in device_dbs]
  if not phones and push.has_devices(me.user_db):
    return None
  return UncleBell(push.public_key(), phones, not phones)


def house(people, photo_dbs, day):
  """What is going on in it on the morning of that day (family_morning.House)."""
  at, before = family_morning.on(day), family_morning.on(day - timedelta(days=1))
  is_new = lambda when: bool(when) and before <= when < at
  small = [one for one in people if family.has_room(one, day)]
  # As the small ones see the others.
  lives = family.lives(people, small[0], at)
  uncles = family.uncles(people, lives)
  eve = family_midnight.eve(at)
  year = eve.year if eve else day.year
  # A card isn't news: it has its own (family_morning.py).
  hung = [one for one in small if one.drawing and not family_room.for_year(one.drawing)]
  return family_morning.House(
    people=people,
    lives=lives,
    ready={one.id for one in small if family_room.for_year(one.db.card) == year},
    uncles=uncles,
    has_film=len(photo_dbs) > 1,
    came=[one for one in people if is_new(one.db.came)],
    drawn=[one for one in hung if is_new(family_midnight.opened(one.drawing))],
    photos=sum(is_new(db.created) for db in photo_dbs),
  )


def mornings(people, photo_dbs, now):
  """What the next one says to each of the small ones, for the keeper to see. None in a house
  without any."""
  day = family_morning.next_day(now)
  small = [one for one in people if family.has_room(one, day)]
  if not small:
    return None
  hears = awake(people, model.FamilyDevice.query(), day)
  then = house(people, photo_dbs, day)
  says = lambda one: family_morning.morning([one], then, day)
  ones = [One(one, says(one), one.id in hears) for one in small]
  return Mornings(push.public_key(), day, ones, not all(family.signs_in(one) for one in small))


def ring(device_dbs, who, says, day, ttl):
  """A morning on these phones. True if one of them took it."""
  endpoint, values, part = says.to
  # The day makes it another address than yesterday's: a page that has been open since then
  # would only go to that part of it, and not look again.
  url = flask.url_for(endpoint, morning=day.strftime('%m%d'), **values)
  url += '#' + part if part else ''
  return push.deliver(device_dbs, who, says.title, says.body, url, TAG, ttl, again=True)


def hello(device_db, is_uncle=False):
  """Right after they tap the bell, so that they hear how it is."""
  title, body = (
    '🔔 ' + _('Ντιν ντον!'),
    _('Έτσι θα χτυπάω όταν τα παιδιά έχουν μια ιδέα.')
    if is_uncle
    else _('Έτσι θα χτυπάω κάθε πρωί στις 10, με τα νέα του σπιτιού.'),
  )
  return push.deliver([device_db], device_db.person.id(), title, body, flask.url_for('family'), TAG)


def by_lang(device_dbs):
  """[(one of them, all that speak its language)]."""
  lang_of = lambda device_db: device_db.lang
  some = [list(ones) for _lang, ones in itertools.groupby(sorted(device_dbs, key=lang_of), lang_of)]
  return [(ones[0], ones) for ones in some]


def tell(person, write, tag):
  """What is for somebody alone, on every phone of theirs: those that ring for the family, and
  of a member those of their clubs. write() gives its (title, body, url) in the language of
  each. True if one of them took it."""
  device_dbs = model.FamilyDevice.query(model.FamilyDevice.person == person.db.key).fetch()
  some = by_lang(device_dbs)
  if person.user_db:
    here = {db.key.id() for db in device_dbs}
    sub_dbs = model.PushSubscription.of(person.user_db.key)
    some.append((person.user_db, [db for db in sub_dbs if db.key.id() not in here]))
  rung = False
  for speaks, ones in some:
    if not ones:
      continue
    with push.in_lang(speaks):
      title, body, url = write()
    rung |= push.deliver(ones, person.id, title, body, url, tag, again=True)
  return rung


def ring_all(now):
  """Good morning to all the houses. Returns on how many phones."""
  day = panta_rhei.to_local(now).date()
  ttl = push.ttl_until(family_morning.on(day) + family_morning.LASTS, now)
  # An admin may open the job at any time: nobody is to wake up at three because of that.
  if now < family_morning.on(day) - EARLY or not ttl:
    return 0
  found, houses, rung = {}, {}, 0
  for device_db in model.FamilyDevice.query():
    found.setdefault(device_db.person, []).append(device_db)
  for key, person_db in zip(found, ndb.get_multi(list(found))):
    # One house that something is wrong with doesn't leave the others without theirs.
    try:
      rung += _ring_for(person_db, found[key], houses, day, ttl) if person_db else 0
    except Exception:
      logging.exception('family.morning failed')
  return rung


def _ring_for(person_db, device_dbs, houses, day, ttl):
  home = person_db.home
  if home not in houses:
    people = family.everyone(home)
    houses[home] = people, model.FamilyPhoto.of(home)
  people, photo_dbs = houses[home]
  person = next((one for one in people if one.db.key == person_db.key), None)
  kids = family.wakes(person, people, day) if person else []
  # The job may run again.
  if not kids or not memcache.add('%s-%s-%s' % (TAG, person.id, day), 1, time=push.TTL):
    return 0
  rung = 0
  for speaks, some in by_lang(device_dbs):
    with push.in_lang(speaks):
      says = family_morning.morning(kids, house(people, photo_dbs, day), day)
      rung += ring(some, person.id, says, day, ttl)
  return rung
