"""The good morning of the small ones (family_morning.py): the bell that turns it on, for the
phone it is tapped on (macro/family_morning.html, site/family-morning.ts), and the job that
rings them all at ten. Its keeper can hear the next one of each of them first. The bell of
the grown-ups is the same one: for the ideas out of the box of a Sunday, and for when one of
the small ones is done with their mission."""

from datetime import datetime
import logging

import flask

import auth
import family
import family_missions
import family_phones
import i18n
import model
import push
import slam_store

from main import app
from .family import at_home
from .family import family_only
from .family import keeper_only
from .family import small_too


def tapped_on(person, data):
  """The phone that they have in their hands, not saved yet."""
  device = push.read(data.get('subscription'))
  if not device:
    flask.abort(400)
  return model.FamilyDevice(person=person.db.key, lang=i18n.get_lang(), **device)


@app.route('/family/mornings/', methods=['POST'])
@family_only
@small_too
def family_mornings():
  """{"on": true, "subscription": {...}} or {"on": false, "endpoint": "..."}."""
  (people, me), today = at_home(), slam_store.today()
  wakes = not me.guest and family.wakes(me, people, today)
  if not wakes and not family_missions.hears(me, people, today):
    flask.abort(404)
  data = flask.request.get_json(silent=True) or {}
  if data.get('on'):
    device_db = tapped_on(me, data)
    device_db.put()
    family_phones.hello(device_db, is_grown=not wakes)
  else:
    phone = push.subscription_id(data.get('endpoint') or '')
    device_db = model.FamilyDevice.get_by_id(phone)
    if device_db and device_db.person == me.db.key:
      device_db.key.delete()
    # It may still ring for their clubs, or for something on the TV.
    keeps = bool(push.rings_for(data.get('endpoint')) - {'family'})
    return flask.jsonify(on=False, keeps=keeps)
  return flask.jsonify(on=True)


@app.route('/family/mornings/try/', methods=['POST'])
@keeper_only
def family_mornings_try():
  """{"subscription": {...}, "person": id}: what the next one says to one of them, on this
  phone and now. Nothing is kept of it."""
  people, me = at_home()
  data = flask.request.get_json(silent=True) or {}
  device_db = tapped_on(me, data)
  photo_dbs = model.FamilyPhoto.of(me.home)
  coming = family_phones.mornings(people, photo_dbs, datetime.utcnow())
  ones = coming.ones if coming else []
  one = next((one for one in ones if one.person.id == data.get('person')), None)
  if not one:
    flask.abort(404)
  rang = family_phones.ring([device_db], me.id, one.says, coming.day, ttl=60)
  return flask.jsonify(rang=rang)


@app.route('/admin/cron/family/')
@auth.cron_required
def family_mornings_cron():
  """Every day at ten (cron.yaml). An admin may open it too, so it says nothing of them."""
  logging.info('cron.family rang=%d', family_phones.ring_all(datetime.utcnow()))
  return 'cron.family'
