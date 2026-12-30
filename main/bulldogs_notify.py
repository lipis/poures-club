"""What the Bulldogs hear about their evenings (bulldogs.py), and when: on their phone only
(push.py), in deferred tasks and in the language of each.

1. Somebody has called one: everybody who isn't in yet, after QUIET. When it's gone by then,
   nobody ever hears of it.
2. It starts at another hour, or it's off: whoever is in, after the same QUIET. Not whoever
   changed it. When they have heard that it's off and it isn't after all, they hear that too.
3. On the day itself, in the morning: whoever is in, unless it was called on that day.

All of it is worth hearing until the evening starts."""

from datetime import datetime

import flask
from google.appengine.ext import deferred
from google.appengine.ext import ndb

import bulldogs
import club_notify
from i18n import gettext as _
import push

WAIT = int(bulldogs.QUIET.total_seconds())


def called(evening_db):
  deferred.defer(tell_called, evening_db.key, evening_db.created, _countdown=WAIT)


def moved(evening_db, by_db):
  """At another hour. When it changes again in the meantime, only the last one is news."""
  deferred.defer(tell_moved, evening_db.key, evening_db.starts_at, by_db.key, _countdown=WAIT)


def off(evening_db, by_db):
  deferred.defer(tell_off, evening_db.key, by_db.key, _countdown=WAIT)


def back_on(evening_db, by_db):
  deferred.defer(tell_back_on, evening_db.key, by_db.key)


###############################################################################
# In a task
###############################################################################
def tell_called(evening_key, created):
  evening_db = still(evening_key)
  if not evening_db or evening_db.created != created:
    return 0
  by_db = evening_db.going_keys[0].get()
  if not by_db:
    return 0
  name = by_db.nickname or by_db.name
  keys = {user_db.key for user_db in bulldogs.members()} - {*evening_db.going_keys}
  return tell(evening_db, keys, lambda: _('{name}: πάμε;', name=name))


def tell_moved(evening_key, starts_at, by_key):
  evening_db = still(evening_key)
  if not evening_db or evening_db.starts_at != starts_at:
    return 0
  return tell(evening_db, going(evening_db, by_key), lambda: _('Άλλαξε η ώρα'))


def tell_off(evening_key, by_key):
  evening_db = evening_key.get()
  if not evening_db or not evening_db.off_key:
    return 0
  return tell(evening_db, going(evening_db, by_key), lambda: _('Ακυρώθηκε'))


def tell_back_on(evening_key, by_key):
  evening_db = still(evening_key)
  if not evening_db:
    return 0
  return tell(evening_db, going(evening_db, by_key), lambda: _('Τελικά πάμε'))


def today(now=None):
  """Cron, in the morning: the evening of today, to whoever is in. Returns how many heard."""
  club_notify.ensure_config()
  now = now or datetime.utcnow()
  day = bulldogs.tonight(now)
  evening_db = still(bulldogs.key_of(day))
  if not evening_db or bulldogs.to_local(evening_db.created).date() == day:
    return 0
  return tell(evening_db, going(evening_db), lambda: 'Bulldogs', now)


def still(evening_key):
  """The evening, None if it is gone or off."""
  evening_db = evening_key.get()
  return evening_db if evening_db and not evening_db.off_key else None


def going(evening_db, but=None):
  return {key for key in evening_db.going_keys if key != but}


def tell(evening_db, keys, write, now=None):
  """write() says what is new, in the language of each. Then when it is, and why. Phones lie on
  the table for everybody to read, so if it is about a summit only the page says so."""
  club_notify.ensure_config()
  now, count = now or datetime.utcnow(), 0
  if not bulldogs.is_coming(evening_db, now):
    return 0
  member_dbs = bulldogs.members()
  for user_db in ndb.get_multi(list(keys & push.on_keys())):
    if not bulldogs.is_member(user_db):
      continue
    with push.in_lang(user_db):
      reason = bulldogs.reason(evening_db, member_dbs, now, hush=True)
      hour = bulldogs.to_local(evening_db.starts_at).strftime('%H:%M')
      title, body = write(), '%s, %s. %s' % (bulldogs.when_text(evening_db, now), hour, reason)
      url = flask.url_for('club_bulldogs')
    ttl = push.ttl_until(evening_db.starts_at + bulldogs.STILL_ON, now)
    tag = 'bulldogs-%s' % evening_db.key.id()
    count += push.send(user_db, title, body, url, tag=tag, ttl=ttl, again=True)
  return count
