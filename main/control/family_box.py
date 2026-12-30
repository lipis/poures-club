"""What the small ones of a family put in the box of a Sunday, and what they take out of it
again (family_box.py). The box itself is on the page of the family (macro/family_box.html), and
site/family-box.ts sends each paper from there."""

from datetime import datetime

import flask

import family_box
import family_notes
import model

from main import app
from .family import at_home
from .family import family_only
from .family import small_too


def paper_of(person_id, day):
  """Whose paper it is, when whoever is looking may write on it that day."""
  people, me = at_home()
  kids = family_notes.writers(me, people, day)
  return next((kid for kid in kids if kid.id == person_id), None) or flask.abort(404)


@app.route('/family/box/', methods=['POST'])
@family_only
@small_too
def family_box_put():
  """{"person": id, "spark": what it asked, "text": what they wrote}."""
  now, data = datetime.utcnow(), flask.request.get_json(silent=True) or {}
  day = family_box.sunday(now, late=family_box.LATE)
  if not day:
    flask.abort(409)
  kid = paper_of(data.get('person'), day)
  spark, text = data.get('spark'), family_box.read(data.get('text'))
  if spark not in family_box.BY_KEY or not text:
    flask.abort(400)
  note_db = family_notes.put(kid, day, spark, text, now) or flask.abort(409)
  return flask.jsonify(note=note_db.key.id())


@app.route('/family/box/<int:note_id>/out/', methods=['POST'])
@family_only
@small_too
def family_box_out(note_id):
  """Not once their uncles have it."""
  now = datetime.utcnow()
  note_db = model.FamilyNote.get_by_id(note_id) or flask.abort(404)
  paper_of(note_db.person, note_db.day)
  if family_notes.is_out(note_db, now):
    flask.abort(409)
  note_db.key.delete()
  return flask.jsonify(out=True)
