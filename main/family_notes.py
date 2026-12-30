"""What the small ones of a family put in the box of a Sunday (family_box.py): on whose page the
box is, who reads what is in it, and the phones that ring with it. Whoever asks for something of
it gets it from here, so there is one place that knows who may."""

from collections import namedtuple
import itertools

import flask
from google.appengine.ext import deferred

import club_notify
import family
import family_box
import family_phones
from i18n import plural
import kin
import model

TAG = 'family-ideas'

# kids: who writes in it. sparks: (key, what it asks) of every paper of the day. at: how many
# are in it already. readers: who it is for.
Box = namedtuple('Box', 'day kids sparks at readers')
Kid = namedtuple('Kid', 'person left')  # left: papers
Idea = namedtuple('Idea', 'person asks text')
# last: what came out of the box of `day`, while that is the last one. older: [(the day, its
# ideas)]. bell: family_phones.UncleBell. readers: who reads them all. tries: a Box for the
# keeper to try out.
Ideas = namedtuple('Ideas', 'day last older bell readers tries')


def uncles_of(kids, people):
  """The uncles and aunts of some of the small ones, each of them once."""
  found = {one.id: one for kid in kids for one in kin.uncles_of(kid, people)}
  return list(found.values())


def reads(me, people):
  """Whose ideas somebody reads: those they are an uncle or an aunt of, and nobody's when they
  are only here with a key."""
  if me.guest:
    return []
  return [one for one in people if me.id in {it.id for it in kin.uncles_of(one, people)}]


def hears(me, people, day):
  """Whether it rings for somebody: one of theirs is still small."""
  return any(family.has_room(one, day) for one in reads(me, people))


def writers(me, people, day):
  """Who writes on the page of somebody: whoever is small, or their kids without an account."""
  kids = [] if me.guest else family.wakes(me, people, day)
  return [kid for kid in kids if kin.uncles_of(kid, people)]


def _in_box(kid, day):
  kind = model.FamilyNote
  return kind.query(kind.person == kid.id, kind.day == day).fetch()


def _box(kids, people, day, used):
  sparks = [(spark.key, family_box.asks(spark.key, day)) for spark in family_box.sparks(day)]
  ones = [Kid(kid, max(0, family_box.PAPERS - used.get(kid.id, 0))) for kid in kids]
  return Box(day, ones, sparks, sum(used.values()), uncles_of(kids, people))


def box(me, people, now):
  """The one on the page of whoever is looking, or None: it isn't Sunday, or nobody there has
  somebody to write to."""
  day = family_box.sunday(now)
  kids = writers(me, people, day) if day else []
  return _box(kids, people, day, {kid.id: len(_in_box(kid, day)) for kid in kids}) if kids else None


def is_out(note_db, now):
  """Whether it is with their uncles by now, and not in the hand of who wrote it any more."""
  return now - note_db.created >= family_box.SLIP


def put(kid, day, spark, text, now):
  """In it goes. None when there is no paper left."""
  note_dbs = _in_box(kid, day)
  for note_db in note_dbs:
    if note_db.text == text and not is_out(note_db, now):
      return note_db  # a second tap
  if len(note_dbs) >= family_box.PAPERS:
    return None
  note_db = model.FamilyNote(
    home=kid.home, person=kid.id, day=day, spark=spark, text=text, created=now
  )
  note_db.put()
  deferred.defer(tell, note_db.key, _countdown=family_box.SLIP.total_seconds())
  return note_db


def _idea(note_db, person):
  return Idea(person, family_box.asks(note_db.spark, note_db.day), note_db.text)


def ideas(me, people, now, has_box=False):
  """All that whoever is looking reads, the last one first. None for whoever isn't an uncle or
  an aunt. A keeper who isn't has only the box, to try it out: nothing that is in it. has_box:
  the real one is on the same page."""
  coming = family_box.next_sunday(now)
  mine = {one.id: one for one in reads(me, people)}
  small = [one for one in people if family.has_room(one, coming) and kin.uncles_of(one, people)]
  theirs = [one for one in small if one.id in mine]
  tried = small[:1] if me.is_keeper and not has_box else []
  kind = model.FamilyNote
  note_dbs = kind.of(me.home, kind.home == me.home) if mine else []
  note_dbs = [db for db in note_dbs if db.person in mine and is_out(db, now)]
  if not note_dbs and not theirs and not tried:
    return None
  note_dbs.sort(key=lambda db: db.created, reverse=True)
  days = [
    (day, [_idea(db, mine[db.person]) for db in some])
    for day, some in itertools.groupby(note_dbs, lambda db: db.day)
  ]
  # All week, and until the first one of the next Sunday is in.
  is_last = bool(days) and coming - days[0][0] <= family_box.WEEK
  day, last = days[0] if is_last else (None, [])
  return Ideas(
    day=day,
    last=last,
    older=days[is_last:],
    bell=family_phones.uncle_bell(me) if theirs else None,
    readers=uncles_of(theirs or tried, people),
    tries=_box(tried, people, coming, {}) if tried else None,
  )


def whose(ideas):
  """Who had some of these, each of them once."""
  return list({one.person.id: one.person for one in ideas}.values())


###############################################################################
# On the phones of their uncles
###############################################################################
def tell(note_key):
  """Once they can't take it out any more. All that they have written that day is in it, so
  the next one takes the place of this."""
  club_notify.ensure_config()
  note_db = note_key.get()
  people = family.everyone(note_db.home) if note_db else []
  kid = next((one for one in people if one.id == note_db.person), None)
  if not kid:
    return 0
  note_dbs = [db for db in _in_box(kid, note_db.day) if db.created <= note_db.created]
  note_dbs.sort(key=lambda db: db.created, reverse=True)

  def write():
    title = plural(len(note_dbs), '{name} έχει μια ιδέα!', '{name} έχει {n} ιδέες!')
    title = '💡 ' + title.format(name=kid.nickname, n=len(note_dbs))
    said = [_idea(db, kid) for db in note_dbs]
    # Another address every time: a page that has been open since the last one would only go to
    # that part of it, and not look again.
    url = flask.url_for('family', idea=note_key.id(), _anchor='ideas')
    return title, '\n'.join('%s %s' % (one.asks, one.text) for one in said), url

  tag = '%s-%s-%s' % (TAG, kid.id, note_db.day)
  return sum(family_phones.tell(uncle, write, tag) for uncle in kin.uncles_of(kid, people))
