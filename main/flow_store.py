"""The river of the last twelve months (flow.py) in the datastore: what Garmin said last, and
who of us is in it.

Everybody in one of the clubs with a watch is, once we know their months: they show them on
their Garmin to everybody, or have brought a file (watches.py). The others are somewhere in
OUT, and nobody makes up a month for them."""

import collections
from datetime import date

from google.appengine.api import memcache
from google.appengine.ext import ndb

import clubs
import flow
import model
from once import once
import slam_store
import watches

PAGE = 'flow'  # as one of the clubs, where a page says which one it is
LOG = 'flow'  # the RunLog with what Garmin said
KEEP = 30 * 24 * 3600

# Why somebody isn't in it: they came after the last pull, their Garmin doesn't show their months
# to everybody, or they haven't said yet where theirs come from.
OUT = PULL, MONTHS, WATCH = 'pull', 'months', 'watch'

# now: the day that it goes up to. people: a flow.Person for everybody in it, in the order of
# today. out: {why: [member]}.
River = collections.namedtuple('River', 'now people out')


@once
def pulled():
  """What the last pull from Garmin brought, as flow.clean() made it, or {}."""
  log_db = model.RunLog.get_by_id(LOG)
  return log_db.data if log_db else {}


def showing(data):
  return {garmin_id for garmin_id, months in data.get('people', {}).items() if months}


def save(file):
  """Puts a pull in the place of the last one: (who showed their months then, who does now).
  When nobody does it changes nothing: more likely Garmin forgot who is asking."""
  data, old = flow.clean(file), pulled()
  if showing(data):
    model.RunLog(id=LOG, data=data).put()
    return showing(old), showing(data)
  return set(), set()


@once
def members():
  query = model.User.query(model.User.clubs.IN(clubs.GARMIN))
  return [db for db in query.fetch() if db.active]


def garmin_ids():
  """Whose months a pull has to ask for."""
  return sorted({db.garmin.lower() for db in members() if db.garmin and db.watch == watches.GARMIN})


def files_of(user_dbs):
  """{member id: (their months, the day that they brought them)} of whoever has a file. All of
  their runs are a lot to read for so little, so that waits in memcache until the next file."""
  keys = [ndb.Key(model.Watch, db.key.id()) for db in user_dbs if db.watch in watches.FILES]
  named = {
    'flow:%s:%s' % (db.key.id(), db.modified.isoformat()): db for db in ndb.get_multi(keys) if db
  }
  known, found = memcache.get_multi(list(named)), {}
  for name, file_db in named.items():
    months = known.get(name)
    if months is None:
      log_db = model.Watch.keys_of(file_db.key.id())[1].get()
      months = flow.of_log(log_db.data) if log_db else {}
      memcache.set(name, months, time=KEEP)
    found[file_db.key.id()] = months, file_db.brought
  return found


@once
def river():
  """Everybody who flows, up to the day that Garmin told us last."""
  data, today, user_dbs = pulled(), slam_store.today(), members()
  now = date.fromisoformat(data['until']) if data else today
  files = files_of(user_dbs)
  people, out = [], {why: [] for why in OUT}
  for user_db in user_dbs:
    if user_db.key.id() in files:
      months, brought = files[user_db.key.id()]
      until = brought if brought < now else None
      people.append(flow.Person(user_db, flow.lately(months, now, until), until))
    elif user_db.watch in watches.FILES or not user_db.garmin:
      out[WATCH].append(user_db)
    elif missing(user_db.garmin):
      out[missing(user_db.garmin)].append(user_db)
    else:
      months = data['people'][user_db.garmin.lower()]
      people.append(flow.Person(user_db, flow.lately(months, now), None))
  return River(now, flow.shuffled(people, lambda one: one.member.key.id(), today), out)


def missing(garmin_id):
  """What keeps this Garmin out of the river, one of OUT or '', as garmin_club.missing() says it
  of the records."""
  if not garmin_id:
    return ''
  months = pulled().get('people', {}).get(garmin_id.lower())
  return '' if months else PULL if months is None else MONTHS
