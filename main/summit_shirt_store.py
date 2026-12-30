"""Who wants which T-shirt of a summit (summit_shirts.py), and in what size.

Everybody says it for themselves: on the page of a summit that they were at and, before it, on the
one where the next is decided (control/summit_vote.py). The size is asked once, with the first
shirt, and only they and whoever orders see it.

The next summit isn't in the list yet, so what they want from it is under next_ref(). Once it is
there, where and when the vote had it, all of that goes with it (settle())."""

import collections

from google.appengine.ext import ndb

import model
import summit_cities

BALLOT = 'next'  # the one model.SummitBallot

Wish = collections.namedtuple('Wish', 'user_db size ref style')


def next_ref(year):
  return 'next-%d' % year


def _split(want):
  ref, _slash, style = want.partition('/')
  return ref, style


def wishes(ref=None):
  """Every shirt that somebody wants, of this summit or of all of them, by name."""
  shirts_dbs = [db for db in model.SummitShirts.query() if db.wants]
  user_dbs = ndb.get_multi([ndb.Key(model.User, db.key.id()) for db in shirts_dbs])
  theirs = [
    (user_db, db) for user_db, db in zip(user_dbs, shirts_dbs) if user_db and user_db.active
  ]
  theirs.sort(key=lambda pair: (pair[0].nickname or pair[0].name).lower())
  found = [Wish(user_db, db.size, *_split(want)) for user_db, db in theirs for want in db.wants]
  return [wish for wish in found if ref in (None, wish.ref)]


def size_of(user_db):
  shirts_db = model.SummitShirts.get_by_id(user_db.key.id())
  return shirts_db.size if shirts_db else None


@ndb.transactional()
def say(user_id, ref, style, size=None, back=False):
  """The button says what it does, so a tap that arrives twice does it once."""
  shirts_db = model.SummitShirts.get_by_id(user_id) or model.SummitShirts(id=user_id)
  want = '%s/%s' % (ref, style)
  others = [one for one in shirts_db.wants if one != want]
  shirts_db.wants = others if back else [*others, want]
  shirts_db.size = size or shirts_db.size
  shirts_db.put()


@ndb.transactional()
def _move(key, ref, to):
  shirts_db = key.get()
  moved = []
  for want in shirts_db.wants:
    of, style = _split(want)
    if of != ref:
      moved.append(want)
    elif to:
      moved.append('%s/%s' % (to, style))
  if moved != shirts_db.wants:
    shirts_db.wants = moved
    shirts_db.put()


def forget(ref, to=None):
  """What everybody wanted from a summit goes with it, or to another one."""
  for key in model.SummitShirts.query().fetch(keys_only=True):
    _move(key, ref, to)


def was_next(summit_db):
  """Whether it is the one that the vote decided: the same year, and in the same place."""
  ballot_db = model.SummitBallot.get_by_id(BALLOT)
  if not ballot_db or not ballot_db.city or not ballot_db.weekend:
    return False
  city = summit_cities.BY_KEY.get(ballot_db.city)
  year = int(ballot_db.weekend[:4])
  return bool(city) and not summit_db.apart and year in summit_cities.been(city, [summit_db])


def settle(summit_db):
  if was_next(summit_db):
    forget(next_ref(summit_db.year), to=summit_db.key.id())


def drop(summit_db):
  """This one goes, and what everybody wanted from it. But if the vote had decided it, that waits
  at the vote again."""
  forget(summit_db.key.id(), to=next_ref(summit_db.year) if was_next(summit_db) else None)


def join(user_key, old_keys):
  """These accounts were all one person's: what they wanted goes to the one that stays."""
  keys = [ndb.Key(model.SummitShirts, key.id()) for key in (user_key, *old_keys)]
  found = [db for db in ndb.get_multi(keys) if db]
  if found:
    size = next((db.size for db in found if db.size), None)
    wants = list(dict.fromkeys(want for db in found for want in db.wants))
    model.SummitShirts(key=keys[0], size=size, wants=wants).put()
    ndb.delete_multi(keys[1:])
