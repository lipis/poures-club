"""How far each of the small ones of a family is with their mission (family_patch.py), what they
did last, and who the others are still waiting for. And the phones of the grown-ups, which ring
when one of them is done, and say when it is time for the next one. Whoever asks for something of
it gets it from here."""

from collections import namedtuple
from datetime import datetime

import flask
from google.appengine.api import memcache
from google.appengine.ext import deferred
from google.appengine.ext import ndb

import club_notify
import family
import family_clock
import family_patch
import family_phones
from i18n import gettext as _
import model
import panta_rhei
import push

TAG = 'family-mission'

# One of them on it. done: {what they have found: when}, and left: the tasks that are not in it.
# deed: the latest thing that they did in the house, `ago` days ago. counts: whether it waits
# for them. since: how many days ago they were done with it, or None.
Member = namedtuple('Member', 'person done left deed ago counts since')
# crew: all of the small ones. mine: those of them that whoever is looking finds things for.
# waits: who isn't done with it. is_over: nobody. fresh: who has been done with it for a few days
# only. bell: for a grown-up who has no other one on the page (family_phones.UncleBell).
Mission = namedtuple('Mission', 'patch crew mine waits is_over fresh bell')


def member(person, done, now):
  """How far one of them is. done: {what they have found: when}, of all the missions."""
  patch = family_patch.current()
  done = {task.key: done[task.key] for task in patch.tasks if task.key in done}
  deed = family_patch.last_deed(patch, done, person.db, now)
  at = family_patch.finished(patch, done)
  days = lambda when: family_patch.days_ago(when, now)
  return Member(
    person=person,
    done=done,
    left=family_patch.left(patch, done),
    deed=deed,
    ago=days(deed.at) if deed else None,
    # Whoever will never come in keeps nobody waiting. Of those without an account nobody knows
    # before they have started, on the phone of a parent.
    counts=family.signs_in(person) or bool(done),
    since=days(at) if at else None,
  )


def crew(people, home, now):
  """Everybody small in that house, in the order that they are in `people`."""
  today, found = panta_rhei.to_local(now).date(), model.FamilyStitch.by_person(home)
  small = [one for one in people if family.has_room(one, today)]
  return [member(one, found.get(one.id, {}), now) for one in small]


def waits(some):
  return [one for one in some if one.counts and one.left]


def mission(me, people, now, bell=False):
  """The one that the house is on, for whoever is looking, or None: nobody in it is small. bell:
  nothing else on the page asks them for one."""
  some, today = crew(people, me.home, now), panta_rhei.to_local(now).date()
  if not some:
    return None
  mine = {one.id for one in finds(me, people, today)}
  waiting = waits(some)
  return Mission(
    patch=family_patch.current(),
    crew=some,
    mine=[one for one in some if one.person.id in mine],
    waits=waiting,
    is_over=not waiting and any(one.counts for one in some),
    fresh=[one for one in some if one.since is not None and one.since < family_patch.FRESH],
    bell=family_phones.uncle_bell(me) if bell and hears(me, people, today) else None,
  )


def finds(me, people, today):
  """Whose patch it is that somebody sews on: their own, or that of their kids who have no
  account to do it from."""
  return [] if me.guest else family.wakes(me, people, today)


def _is_grown(person, today):
  return not family.younger(person, family_clock.GROWN, today)


def hears(me, people, today):
  """Whether somebody hears of it when one of them is done: every grown-up in the house."""
  small = any(family.has_room(one, today) for one in people)
  return small and not me.guest and _is_grown(me, today)


def sew(kids, what, now, by):
  """They have found it. by: whose phone it was on, who doesn't have to hear of it. Returns
  {who: how much they have found}."""
  tasks, count = family_patch.current().tasks, {}
  for kid in kids:
    keys = [model.FamilyStitch.key_of(kid.id, task.key) for task in tasks]
    found = {db.what for db in ndb.get_multi(keys) if db}
    if what not in found:
      key = model.FamilyStitch.key_of(kid.id, what)
      model.FamilyStitch(key=key, home=kid.home, person=kid.id, what=what, created=now).put()
      found.add(what)
      if len(found) == len(tasks):
        deferred.defer(tell, kid.home, kid.id, by)
    count[kid.id] = len(found)
  return count


def tell(home, person_id, by):
  """On the phones of the grown-ups: one of the small ones is done, and who is still on it."""
  club_notify.ensure_config()
  now = datetime.utcnow()
  people, today = family.everyone(home), panta_rhei.to_local(now).date()
  some = crew(people, home, now)
  one = next((one for one in some if one.person.id == person_id), None)
  tag = '%s-%s-%s' % (TAG, family_patch.current().key, person_id)
  # Two taps at once may both have been the last one.
  if not one or one.left or not memcache.add(tag, 1, time=push.TTL):
    return 0
  waiting = waits(some)

  def write():
    title = '🧑‍🚀 ' + _('{name}: αποστολή εξετελέσθη!', name=one.person.nickname)
    if waiting:
      names = ', '.join(each.person.nickname for each in waiting)
      body = _('Όλο το σήμα είναι ραμμένο. Ακόμα σε αποστολή: {names}.', names=names)
    else:
      body = _('Τελείωσαν όλοι! Ώρα για την επόμενη αποστολή.')
    # Another address than the one before: a page that has been open since then would only go
    # to that part of it, and not look again.
    return title, body, flask.url_for('family', done=person_id, _anchor='mission')

  grown = [each for each in people if each.id != by and _is_grown(each, today)]
  return sum(family_phones.tell(each, write, tag) for each in grown)
