"""The generations of the family by name: /family/generations/ (family_cohorts.py)."""

import flask

import family
import family_cohorts
import slam_store

from main import app
from .family import at_home
from .family import family_only
from .family import private


@app.route('/family/generations/')
@family_only
def family_cohorts_view():
  people, me = at_home()
  return private(
    'family_cohorts.html',
    title='Οι γενιές μας',
    og_image=flask.url_for('og_family'),
    found=family_cohorts.members(people),
    mine=family_cohorts.of(me.birthday),
    keeper=family.keeper(people),
    me=me,
    today=slam_store.today(),
  )
