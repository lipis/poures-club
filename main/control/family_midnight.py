"""The cards that the small ones of the family have made for the new year
(family_midnight.py), for the film to bring out as soon as it is here
(site/family-midnight.ts). They draw them in control/family_room.py."""

from datetime import datetime

import flask
from google.appengine.ext import ndb

import family
import family_midnight
import family_room
import model
import panta_rhei
import seasons
import slam_store

from main import app
from .family import at_home
from .family import family_only
from .family import private
from .family_room import art_of


@app.route('/family/midnight/')
@family_only
def family_midnight_cards():
  """All of them, each to draw itself, those of the oldest first. A 204 means that the year
  is still the old one, by the clock over here. In a rehearsal (?rehearsal) the keeper gets
  a drawing of nobody's: those of the kids aren't seen any earlier."""
  people, me = at_home()
  now, today = datetime.utcnow(), slam_store.today()
  people = sorted((one for one in people if one.birthday), key=lambda one: one.birthday)
  eve = family_midnight.eve(now)
  if eve and me.is_keeper and 'rehearsal' in flask.request.args:
    blank, lines = (panta_rhei.stamp(now), eve.year), family_room.SAMPLE_CARD
    small = [person for person in people if family.has_room(person, today)]
    drawings = [family.drawing(one, family_room.name_of(one.id, *blank)) for one in small]
  elif seasons.new_year(today) != today.year:
    return '', 204
  else:
    whose = {one.db.card: one for one in people if family_room.for_year(one.db.card) == today.year}
    there = ndb.get_multi([ndb.Key(model.FamilyDrawing, sheet) for sheet in whose])
    sheets = [db.key.id() for db in there if db and not db.gone]
    drawings, lines = [family.drawing(whose[sheet], sheet) for sheet in sheets], None
  cards = [(drawing, art_of(drawing, lines)) for drawing in drawings]
  return private('bit/family_cards.html', cards=cards)
