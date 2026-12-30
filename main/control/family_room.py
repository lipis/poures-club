"""Somebody's own page in the family, /family/@<username>/. It is their life running
(family_clock.py), and of a small one it is a room to do up (family_room.py): what they
pick for it, and what they draw. That is for them, their parents and the keeper
(family.does_up), and it saves itself. The table they draw on is a page of its own, and
what hangs is for everybody in their family and nobody else."""

from datetime import datetime
import json
import time

import flask
from google.appengine.ext import ndb
from markupsafe import Markup

import family
import family_clock
import family_midnight
import family_missions
import family_phones
import family_room
from i18n import gettext as _
import kin
import model
import panta_rhei
import slam_store
import summits
import util

from main import app
from .family import TapForm
from .family import at_home
from .family import cards_of
from .family import family_only
from .family import family_person
from .family import keep
from .family import named
from .family import private
from .family import small_too

# What they press on a drawing: their animal, or whoever goes along the road at their age.
STAMPS = {*family_room.ANIMALS, *(toy.figure for toy in family_clock.TOYS)}
FIRST = 12  # drawings under the frame: the older ones are behind one more tap
SLOW = 800  # lines: a drawing with more of them doesn't draw itself


@app.route('/family/@<username>/')
@family_only
def family_life(username):
  """Somebody's whole life running, what it has come to and is coming to, and all they
  have drawn. ?drawing= is the one in the frame."""
  now, today = datetime.utcnow(), slam_store.today()
  people, me = at_home()
  person = named(people, username)
  lives = family.lives([person], me, now) if person else {}
  life = person and lives.get(person.id)
  if not life:
    flask.abort(404)
  # A drawing has the number of who made it, and the keeper's id is a word.
  sheets = [] if person.is_keeper else model.FamilyDrawing.sheets(person.id)
  sheet = flask.request.args.get('drawing')
  sheet = sheet if sheet in sheets else next(iter(sheets), None)
  framed = sheet and family.drawing(person, sheet)
  bell = family_phones.bell(me, people, now)
  mission = family_missions.mission(me, people, now)
  crew = {one.person.id: one for one in mission.crew} if mission else {}
  return private(
    'family_life.html',
    title=person.nickname,
    person=person,
    me=me,
    seen=kin.seen_by(me, person, people),
    keeper=family.keeper(people),
    life=life,
    look=life.toy.look if life.toy else family_clock.LOOKS[person.relation.row],
    clock=family_clock.clock([person], lives),
    uncles=family.uncles(people, lives).get(person.id, []),
    rows=panta_rhei.reading(life.start, now),
    coming=family_clock.picked(life.coming()),
    passed=family_clock.picked(life.passed()),
    runs=cards_of(me, people, today),
    does_up=family.does_up(me, person, people, today),
    bell=bell if bell and person.id in {kid.id for kid in bell.kids} else None,
    mission=mission,
    on_it=crew.get(person.id),
    rings=family.rings(me, person, people, today),
    is_theirs=family.is_theirs(me, person, people, today),
    plain=next((toy for toy in family_clock.TOYS if life.toy and toy.look == life.toy.look), None),
    framed=framed,
    art=framed and art_of(framed),
    drawings=[family.drawing(person, one) for one in sheets if one != sheet],
    first=FIRST,
    is_old=sheet in sheets[FIRST + 1 :],
    sample=Markup(family_room.svg(family_room.SAMPLE)),
    in_a_row=summits.in_a_row,
    room=family_room,
    tap=TapForm(),
  )


def art_of(drawing, lines=None):
  """A drawing on the page itself, for it to draw itself there. lines: not its own."""
  lines = lines or json.loads(model.FamilyDrawing.get_by_id(drawing.sheet).lines)
  night, year = family_room.SURFACES[drawing.surface], family_room.for_year(drawing.sheet)
  return Markup(family_room.svg(lines, night, plays=len(lines) <= SLOW, year=year))


def whose_room(username):
  """(whose room it is, their Life), for whoever does it up."""
  people, me = at_home()
  person = named(people, username)
  if not person or not family.does_up(me, person, people, slam_store.today()):
    flask.abort(404)
  return person, family.life_of(person)


def checked():
  if not TapForm().validate_on_submit():
    flask.abort(400)


@app.route('/family/@<username>/room/', methods=['POST'], endpoint='family_room')
@family_only
@small_too
def family_room_pick(username):
  """Their colour or their animal, with one tap. None of them is an answer too: then it is
  as it was, by their age."""
  person, _life = whose_room(username)
  checked()
  picked = {}
  for name, box in (('hue', family_room.CRAYONS), ('animal', family_room.ANIMALS)):
    if name in flask.request.form:
      picked[name] = flask.request.form[name]
      if picked[name] and picked[name] not in box:
        flask.abort(400)
  keep(person.db, **picked)
  return '', 204


@app.route('/family/@<username>/draw/', methods=['GET', 'POST'])
@family_only
@small_too
def family_draw(username):
  """The table with the crayons (site/family-easel.ts). Every time it opens there is a new
  sheet on it, and that goes on the fridge once, however many times they press. In the last
  days of a year it can be a card for the new one (?card), and then it goes in an envelope
  until midnight (family_midnight.py)."""
  person, life = whose_room(username)
  now = int(time.time() * 1000)

  def for_year(sheet):
    if 'card' not in flask.request.values:
      return None
    eve = family_midnight.eve(family_room.taken(family_room.name_of(person.id, sheet)))
    return eve and eve.year

  if flask.request.method == 'POST':
    checked()
    sheet = flask.request.form.get('sheet', 0, type=int)
    try:
      lines = family_room.read(flask.request.form.get('lines', ''), STAMPS)
    except ValueError:
      flask.abort(400)
    if not now - TapForm.Meta.csrf_time_limit * 1000 <= sheet <= now:
      flask.abort(400)
    year = for_year(sheet)
    name = family_room.name_of(person.id, sheet, year)
    model.FamilyDrawing(
      id=name,
      home=person.home,
      person=person.id,
      lines=json.dumps(lines, ensure_ascii=False, separators=(',', ':')),
    ).put()
    keep(person.db, **{'card' if year else 'drawing': name})
    return '', 204
  night, year = family_room.SURFACES[family_room.surface(life.age)], for_year(now)
  return private(
    'family_draw.html',
    'draw-page',
    title=person.nickname,
    person=person,
    toy=life.toy,
    night=night,
    blank=Markup(family_room.svg([], night, year=year)),
    sheet=now,
    year=year,
    room=family_room,
    tap=TapForm(),
  )


@app.route('/family/drawings/<sheet>/<any(paper, wall):surface>.svg')
def family_drawing(sheet, surface):
  me = family_person()
  drawing_db = model.FamilyDrawing.get_by_id(sheet) if me else None
  if not drawing_db or drawing_db.gone or drawing_db.is_secret or drawing_db.home != me.home:
    flask.abort(404)
  artist_db = model.FamilyPerson.get_by_id(drawing_db.person)
  if not artist_db or artist_db.gone:
    flask.abort(404)
  lines, year = json.loads(drawing_db.lines), family_room.for_year(sheet)
  art = family_room.svg(lines, family_room.SURFACES[surface], year=year)
  response = flask.make_response(art)
  response.headers['Content-Type'] = 'image/svg+xml'
  # Never kept by a shared cache, and only ever a picture.
  response.headers['Cache-Control'] = 'private, max-age=86400'
  response.headers['Content-Security-Policy'] = "default-src 'none'; style-src 'unsafe-inline'"
  return response


def whose_drawing(sheet):
  """(who drew it, the FamilyDrawing), for them and for whoever runs their card."""
  people, me = at_home()
  drawing_db = model.FamilyDrawing.get_by_id(sheet)
  artist = drawing_db and drawing_db.person
  person = next((one for one in people if one.id == artist), None)
  if not person or not family.is_theirs(me, person, people, slam_store.today()):
    flask.abort(404)
  if drawing_db.is_secret:
    flask.abort(404)
  return person, drawing_db


def back_to(person):
  return flask.redirect(flask.url_for('family_life', username=person.username))


@app.route('/family/drawings/<sheet>/down/', methods=['POST'])
@family_only
@small_too
def family_drawing_down(sheet):
  """One tap hangs it again, until another one is taken down: then it is gone for good."""
  checked()
  person, drawing_db = whose_drawing(sheet)
  gone = [ndb.Key(model.FamilyDrawing, one) for one in drawing_db.sheets(person.id, gone=True)]
  ndb.delete_multi([key for key in gone if key != drawing_db.key])
  drawing_db.gone = True
  drawing_db.put()
  left = [one for one in drawing_db.sheets(person.id) if one != sheet]
  card = '' if person.db.card == sheet else person.db.card
  keep(person.db, drawing=left[0] if left else '', card=card)
  util.flash_undo(
    _('Κατέβηκε η ζωγραφιά.'),
    _('Αναίρεση'),
    flask.url_for('family_drawing_undo', sheet=sheet),
  )
  return back_to(person)


@app.route('/family/drawings/<sheet>/undo/', methods=['POST'])
@family_only
@small_too
def family_drawing_undo(sheet):
  checked()
  person, drawing_db = whose_drawing(sheet)
  drawing_db.gone = False
  drawing_db.put()
  hung = {sheet, *drawing_db.sheets(person.id)}
  card = person.db.card or (sheet if family_room.for_year(sheet) else '')
  keep(person.db, drawing=max(hung, key=family_midnight.order), card=card)
  return back_to(person)
