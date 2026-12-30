"""The theatre of a house, /family/stage/ (family_stage.py): the dressing room and the play on
one page, and the show on another. Only a house that looks like one has a theatre
(family_homes.Look), and only while somebody small lives in it. In the last days of a year
(family_midnight.py) the play is on the page of the family too, right before the film: whoever
is in it has a pass, and everybody else a ticket (bill())."""

from collections import namedtuple
from datetime import datetime
import json

import flask

import family
import family_homes
import family_midnight
import family_room
import family_stage
from i18n import gettext as _
import model
import seasons
import slam_store

from main import app
from .family import TapForm
from .family import at_home
from .family import family_only
from .family import keep
from .family import named
from .family import private
from .family import small_too
from .family_room import checked

# What they wear is cut out of these, until they have picked a colour for their room.
CLOTHS = ('red', 'green', 'violet', 'cyan', 'orange')

# words: what each piece of the costume is called. called: what they have called their part
# themselves. picks: whether whoever is looking helps them dress.
Star = namedtuple('Star', 'person costume words called cloth picks')

# What is on, and for whoever is looking their own part in it, or the box that they watch from.
Bill = namedtuple('Bill', 'title stars mine box')


def on_stage(me, people):
  """Whoever is small in the house, the oldest first, if there is a theatre in it."""
  today = slam_store.today()
  if not family_homes.look_of(me.home).theatre:
    return []
  small = [one for one in people if family.has_room(one, today)]
  small.sort(key=lambda one: one.birthday)
  return [
    Star(
      one,
      costume := family_stage.costume_of(one.db.costume, place),
      family_stage.names_of(costume),
      one.db.part,
      family_room.CRAYONS[one.db.hue or CLOTHS[place]].paper,
      family.does_up(me, one, people, today),
    )
    for place, one in enumerate(small[: family_stage.STARS])
  ]


def stars_or_404(me, people):
  return on_stage(me, people) or flask.abort(404)


def audience(people, stars):
  """Whoever isn't in it, as they sit in the boxes (family_stage.SEATS)."""
  playing = {star.person.id for star in stars}
  return [one for one in people if one.id not in playing]


def bill(me, people):
  """For the last evening of a year. None where there is no theatre."""
  stars = on_stage(me, people)
  if not stars:
    return None
  mine = next((star for star in stars if star.person.id == me.id), None)
  # Somebody else's ticket isn't for whoever is in the house with a key.
  sits = not mine and not me.guest
  box = [one.id for one in audience(people, stars)].index(me.id) + 1 if sits else None
  return Bill(play_of(me.home, stars)['title'], stars, mine, box)


def play_of(home, stars):
  """What is on, for whoever is on stage."""
  ids = [star.person.id for star in stars]
  play_db = model.FamilyPlay.get_by_id(home)
  if play_db:
    return family_stage.fit(json.loads(play_db.data), ids)
  play = family_stage.first_play(ids, _)
  if seasons.new_year(slam_store.today()):
    play['acts'][-1]['lines'][-1][1] = _('Καλή χρονιά!')
  return play


@app.route('/family/stage/', endpoint='family_stage')
@family_only
def family_stage_view():
  people, me = at_home()
  stars = stars_or_404(me, people)
  return private(
    'family_stage.html',
    'stage-page',
    title='Το θέατρο',
    me=me,
    stars=stars,
    play=play_of(me.home, stars),
    pieces=family_stage,
    # For the browser: what each piece is called, and where the next act is in each.
    names={
      row: [[one.key, _(one.name)] for one in pieces] for row, pieces in family_stage.ROWS.items()
    },
    doors={one.key: one.door for one in family_stage.SETS},
    whose=[*(str(star.person.id) for star in stars), family_stage.GUEST, family_stage.ALL],
    tap=TapForm(),
  )


@app.route('/family/stage/show/')
@family_only
def family_show():
  """The show, on the whole screen (site/family-show.ts)."""
  people, me = at_home()
  stars = stars_or_404(me, people)
  return private(
    'family_show.html',
    'tour-page show-page',
    title='Το θέατρο',
    stars=stars,
    play=play_of(me.home, stars),
    keeper=family.keeper(people),
    watching=audience(people, stars),
    film_is_next=bool(family_midnight.eve(datetime.utcnow())),
    pieces=family_stage,
  )


@app.route('/family/@<username>/costume/', methods=['POST'])
@family_only
@small_too
def family_costume(username):
  """What somebody small wears on stage, and what they call who they are in it."""
  people, me = at_home()
  person = named(people, username)
  star = next((one for one in on_stage(me, people) if person and one.person.id == person.id), None)
  if not star or not star.picks:
    flask.abort(404)
  checked()
  costume = family_stage.worn(flask.request.form)
  if not costume:
    flask.abort(400)
  part = ' '.join(flask.request.form.get('part', '').split())[: family_stage.CALLED].strip()
  keep(person.db, costume=costume, part=part)
  return '', 204


@app.route('/family/stage/play/', methods=['POST'])
@family_only
def family_play():
  """The whole play as whoever keeps the house has it on their desk."""
  people, me = at_home()
  stars = stars_or_404(me, people)
  if not me.is_keeper:
    flask.abort(404)
  checked()
  try:
    sent = json.loads(flask.request.form.get('play', ''))
  except ValueError:
    flask.abort(400)
  play = family_stage.read(sent, [star.person.id for star in stars])
  if not play:
    flask.abort(400)
  model.FamilyPlay(id=me.home, data=json.dumps(play, ensure_ascii=False)).put()
  return '', 204
