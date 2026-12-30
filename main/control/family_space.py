"""Space, for the family: /family/space/ (family_space.py)."""

from datetime import datetime

import flask

import family
import family_missions
import family_space
from i18n import gettext as _
import kin
import slam_store
import summits

from main import app
from .family import at_home
from .family import family_only
from .family import private


@app.route('/family/space/')
@family_only
def family_space_view():
  people, me = at_home()
  now, today = datetime.utcnow(), slam_store.today()
  return private(
    'family_space.html',
    'space-page',
    title='Το διάστημα',
    og_image=flask.url_for('og_family'),
    people=people,
    me=me,
    keeper=family.keeper(people),
    films=family_space,
    names={key: _(name) for key, name in family_space.NAMES.items()},
    steps=[(rocket, family_space.ages(rocket, people)) for rocket in family_space.ROCKETS],
    next_ones=family_space.next_ones(people, today),
    experts=[
      one
      for one in kin.uncles_of(me, people)
      if one.id == family.KEEPER and one.call_url and family.looked_after(me, today)
    ],
    in_a_row=summits.in_a_row,
    festive=family_space.santa(now) is not None,
    mission=family_missions.mission(me, people, now),
    today=today,
  )
