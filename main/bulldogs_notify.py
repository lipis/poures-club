"""What the Bulldogs hear about their evenings (bulldogs.py), and when: on their phone only
(push.py), in deferred tasks and in the language of each.

1. Somebody has called one, or asks for anything else of bulldogs.DOORS: everybody who isn't in
   yet, after QUIET. When it's gone by then, nobody ever hears of it. The night of a
   group (packs.py) is news for the group.
2. It starts at another hour, or it's off: whoever is in, after the same QUIET. Not whoever
   changed it. When they have heard that it's off and it isn't after all, they hear that too.
3. On the day itself, in the morning: whoever is in, unless it was called on that day. Whoever
   is in for more than one of them hears of all of theirs at once.
4. Somebody suggests to change something about their group, after the same QUIET, and when that has
   changed: the rest of the group.
5. A last-minute one (meetups.py): only whoever is invited, after the same QUIET, and when it's off
   or back on.

All of it is worth hearing until the evening starts."""

import collections
from datetime import datetime

import flask
from google.appengine.ext import deferred
from google.appengine.ext import ndb

import bulldogs
import club_notify
import i18n
from i18n import gettext as _
import meetups
import packs
import push

WAIT = int(bulldogs.QUIET.total_seconds())
# What whoever calls one asks the others, when it isn't the beers.
ASKS = {
  bulldogs.FOOD: '{name}: πεινάς;',
  bulldogs.COFFEE: '{name}: πάμε για καφέ;',
  bulldogs.BRUNCH: '{name}: brunch;',
  bulldogs.WORK: '{name}: δουλεύουμε από εκεί;',
}


def called(evening_db):
  deferred.defer(tell_called, evening_db.key, evening_db.created, _countdown=WAIT)


def moved(evening_db, by_db):
  """At another hour. When it changes again in the meantime, only the last one is news."""
  deferred.defer(tell_moved, evening_db.key, evening_db.starts_at, by_db.key, _countdown=WAIT)


def off(evening_db, by_db):
  deferred.defer(tell_off, evening_db.key, by_db.key, _countdown=WAIT)


def back_on(evening_db, by_db):
  deferred.defer(tell_back_on, evening_db.key, by_db.key)


def suggested(pack_db):
  """A vote has started: the group hears of it, and in a week it is over."""
  args = pack_db.key.id(), packs.stamp(pack_db)
  deferred.defer(tell_suggested, *args, _countdown=WAIT)
  deferred.defer(close_vote, *args, _countdown=int(packs.VOTE.total_seconds()) + 1)


def changed(pack_db, idea):
  deferred.defer(tell_changed, pack_db.key.id(), idea)


def invited(meetup_db):
  deferred.defer(tell_meetup, meetup_db.key.id(), 'on', _countdown=WAIT)


def meetup_off(meetup_db):
  deferred.defer(tell_meetup, meetup_db.key.id(), 'off', _countdown=WAIT)


def meetup_back(meetup_db):
  deferred.defer(tell_meetup, meetup_db.key.id(), 'back')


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
  hear = packs.who_hears(evening_db, bulldogs.Book().packs())
  keys = keys if hear is None else keys & hear
  asks = ASKS.get(bulldogs.door_of(evening_db), '{name}: πάμε;')
  return tell([evening_db], keys, lambda: _(asks, name=name))


def tell_moved(evening_key, starts_at, by_key):
  evening_db = still(evening_key)
  if not evening_db or evening_db.starts_at != starts_at:
    return 0
  return tell([evening_db], going(evening_db, by_key), lambda: _('Άλλαξε η ώρα'))


def tell_off(evening_key, by_key):
  evening_db = evening_key.get()
  if not evening_db or not evening_db.off_key:
    return 0
  return tell([evening_db], going(evening_db, by_key), lambda: _('Ακυρώθηκε'))


def tell_back_on(evening_key, by_key):
  evening_db = still(evening_key)
  if not evening_db:
    return 0
  return tell([evening_db], going(evening_db, by_key), lambda: _('Τελικά πάμε'))


def today(now=None):
  """Cron, in the morning: what is on today, to whoever is in. Returns how many heard."""
  club_notify.ensure_config()
  now = now or datetime.utcnow()
  day = bulldogs.tonight(now)
  found = [still(bulldogs.key_of(day, door)) for door in bulldogs.DOORS]
  known = [db for db in found if db and bulldogs.to_local(db.created).date() != day]
  known.sort(key=lambda db: db.starts_at)
  same = collections.defaultdict(set)  # {the places of theirs in known: who is in for just those}
  for key in set().union(*map(going, known)):
    same[tuple(n for n, db in enumerate(known) if key in db.going_keys)].add(key)
  return sum(
    tell([known[n] for n in theirs], keys, lambda: 'Bulldogs', now) for theirs, keys in same.items()
  )


def still(evening_key):
  """The evening, None if it is gone or off."""
  evening_db = evening_key.get()
  return evening_db if evening_db and not evening_db.off_key else None


def going(evening_db, but=None):
  return {key for key in evening_db.going_keys if key != but}


def tell(evening_dbs, keys, write, now=None):
  """write() says what is new, in the language of each. Then when each of them is, and why. Phones
  lie on the table for everybody to read, so if it is about a summit only the page says so."""
  club_notify.ensure_config()
  now, count = now or datetime.utcnow(), 0
  evening_dbs = [db for db in evening_dbs if bulldogs.is_news(db, now)]
  if not evening_dbs or not keys:
    return 0
  member_dbs, last = bulldogs.members(), evening_dbs[-1]
  for user_db in ndb.get_multi(list(keys & push.on_keys())):
    if not bulldogs.is_member(user_db):
      continue
    with push.in_lang(user_db):
      title, body = write(), '. '.join(line(db, member_dbs, now) for db in evening_dbs)
      url = flask.url_for('club_bulldogs')
    ttl = push.ttl_until(last.starts_at + bulldogs.lasts(last), now)
    tag = 'bulldogs-%s' % evening_dbs[0].key.id()
    count += push.send(user_db, title, body, url, tag=tag, ttl=ttl, again=True)
  return count


def line(evening_db, member_dbs, now):
  hour = bulldogs.to_local(evening_db.starts_at).strftime('%H:%M')
  reason = bulldogs.reason(evening_db, member_dbs, now, hush=True)
  return '%s, %s. %s' % (bulldogs.when_text(evening_db, now), hour, reason)


###############################################################################
# The groups with a night of their own
###############################################################################
def tell_suggested(pack_id, asked_at):
  pack_db = bulldogs.Book().pack(pack_id)
  if not pack_db or packs.stamp(pack_db) != asked_at:
    return 0
  keys = {*pack_db.crew_keys} - {*pack_db.yes_keys, *pack_db.no_keys}
  title = lambda: _('{name}: ψηφίζουμε', name=pack_db.name)
  return tell_pack(pack_db, keys, title, pack_db.idea, pack_db.idea_at + packs.VOTE)


def close_vote(pack_id, asked_at):
  """Nobody has to be there for it."""
  book, now = bulldogs.Book(), datetime.utcnow()
  pack_db = book.pack(pack_id)
  if not pack_db or packs.stamp(pack_db) != asked_at:
    return 0
  older_dbs = bulldogs.older(bulldogs.everything(book), now)
  elo = packs.in_pack(pack_db, older_dbs, bulldogs.members())
  pack_db, idea = packs.close(book, pack_id, asked_at, now, elo)
  return tell_changed(pack_id, idea) if idea else 0


def tell_changed(pack_id, idea):
  """All of them: whoever voted wants to know how it went."""
  pack_db = bulldogs.Book().pack(pack_id)
  if not pack_db:
    return 0
  title = lambda: _('{name}: το αλλάξαμε', name=pack_db.name)
  return tell_pack(pack_db, {*pack_db.crew_keys}, title, idea, datetime.utcnow() + packs.VOTE)


def tell_pack(pack_db, keys, write, idea, until):
  club_notify.ensure_config()
  count = 0
  for user_db in ndb.get_multi(list(keys & push.on_keys())):
    if not bulldogs.is_member(user_db):
      continue
    with push.in_lang(user_db):
      title, body = write(), idea_text(idea)
      url = flask.url_for('club_bulldogs') + '#packs'
    ttl = push.ttl_until(until, datetime.utcnow())
    tag = 'bulldogs-pack-%s' % pack_db.key.id()
    count += push.send(user_db, title, body, url, tag=tag, ttl=ttl, again=True)
  return count


def idea_text(idea):
  """What it changes to: the name, the day and the hour, of those that change."""
  words = {**idea}
  if 'weekday' in words:
    words['weekday'] = i18n.WEEKDAYS[i18n.get_lang()][words['weekday']].capitalize()
  return ', '.join(words[name] for name in packs.FIELDS if name in words)


###############################################################################
# The last-minute ones
###############################################################################
def tell_meetup(meetup_id, news):
  """Nobody but whoever is invited and isn't there yet. news: on, off or back."""
  club_notify.ensure_config()
  meetup_db, now, count = bulldogs.Book().meetup(meetup_id), datetime.utcnow(), 0
  if not meetup_db or bool(meetup_db.off_at) != (news == 'off'):
    return 0
  by_db = meetup_db.user_key.get()
  over = meetup_db.starts_at + bulldogs.STILL_ON
  if not by_db or now >= over:
    return 0
  keys = {*meetup_db.invited_keys} - {*meetup_db.here_keys}
  for user_db in ndb.get_multi(list(keys & push.on_keys())):
    if not bulldogs.is_member(user_db):
      continue
    with push.in_lang(user_db):
      name = by_db.nickname or by_db.name
      title = {
        'on': _('{name} σε καλεί', name=name),
        'off': _('Ακυρώθηκε'),
        'back': _('Τελικά πάμε'),
      }[news]
      if meetup_db.starts_at <= now:
        when = _('Τώρα')
      else:
        hour = bulldogs.to_local(meetup_db.starts_at).strftime('%H:%M')
        when = '%s, %s' % (bulldogs.day_text(meetups.day_of(meetup_db), now), hour)
      body = '. '.join(filter(None, ('Bulldogs: %s' % when, meetup_db.why)))
      url = flask.url_for('club_bulldogs') + '#meetups'
    tag = 'bulldogs-meetup-%s' % meetup_id
    ttl = push.ttl_until(over, now)
    count += push.send(user_db, title, body, url, tag=tag, ttl=ttl, again=True, by=by_db.key)
  return count
