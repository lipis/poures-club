"""The bell of the house, /family/@<username>/bell/. The first thing that somebody does here
is say who it is: they ring, and take a selfie with the phone they hold
(site/family-bell.ts). Their window is dark until then, and behind the door is the tour
(family_tour.py). From then on it is their picture everywhere in the family. A tap on their
own face takes another, whenever they like, and whoever runs their card can as well
(family.rings). There is no other way to change it: it is taken there and then, never out
of a file, and only their own family gets it."""

import time

import flask

import family
import model
import photo
import slam_store
import summits

from main import app
from .family import TapForm
from .family import at_home
from .family import family_only
from .family import family_person
from .family import keep
from .family import named
from .family import private
from .family import small_too
from .family_room import checked

SIZE = 512  # pixels: as big as it gets anywhere in the house


@app.route('/family/@<username>/bell/', methods=['GET', 'POST'], endpoint='family_bell')
@family_only
@small_too
def family_bell_view(username):
  """?to= is where the door leads: to the tour, back to their own page, or to the family."""
  people, me = at_home()
  person = named(people, username)
  if not person or not family.rings(me, person, people, slam_store.today()):
    flask.abort(404)
  if flask.request.method == 'POST':
    checked()
    upload = flask.request.files.get('photo')
    try:
      data = photo.square_jpeg(upload.read() if upload else b'', SIZE)
    except photo.PhotoError:
      flask.abort(400)
    now = int(time.time() * 1000)
    model.FamilyFace(id=person.id, data=data).put()
    keep(person.db, face=now)
    return flask.jsonify(picture=family.FACE % (person.id, now))
  theirs = {'username': person.username}
  ways = {
    'tour': ('family_tour', {}) if me.id == person.id else ('family_tour_of', theirs),
    'room': ('family_life', theirs),
  }
  to, values = ways.get(flask.request.args.get('to'), ('family', {}))
  return private(
    'family_bell.html',
    'tour-page bell-page',
    title='Ντιν ντον! Ποιος είναι;',
    person=person,
    people=[one for one in people if not one.is_keeper],
    keeper=family.keeper(people),
    behind=flask.url_for(to, **values),
    in_a_row=summits.in_a_row,
    tap=TapForm(),
  )


@app.route('/family/faces/<int:person_id>/<int:taken>.jpg')
def family_face(person_id, taken):
  """Somebody's selfie. When they took it is in the address for the browser to keep it
  for good: a page that was open before the last one gets the new one."""
  me = family_person()
  person_db = model.FamilyPerson.get_by_id(person_id) if me else None
  if not person_db or person_db.gone or person_db.home != me.home:
    flask.abort(404)
  face_db = model.FamilyFace.get_by_id(person_id)
  if not face_db:
    flask.abort(404)
  response = flask.make_response(face_db.data)
  response.headers['Content-Type'] = 'image/jpeg'
  response.headers['Cache-Control'] = 'private, max-age=31536000, immutable'
  return response
