"""The page of Metrisis (metrisis.py), /academy/metrisis/, there while the Academy has it among its
friends. Going there together is one more outing (control/outings.py)."""

from datetime import datetime

import flask

import academy
import academy_friends
import metrisis
import outings
import slam_store

from i18n import gettext as _
from main import app
from .academy import branch_or_404
from .academy import picture_url
from .history import viewer
from .outings import TIME
from .outings import outings_for


@app.route('/academy/metrisis/')
def academy_metrisis():
  branch, me = branch_or_404(), viewer()
  friend = academy_friends.by_id(metrisis.ID) or flask.abort(404)
  here = slam_store.to_local(datetime.utcnow())
  return flask.render_template(
    'academy/metrisis.html',
    html_class='academy-page metrisis-page',
    title='Metrisis × Poures Academy',
    description=_('Τι λέει ο δρόμος, και τι λέει η μάσκα.'),
    og_image=picture_url(),
    og_image_alt='Poures Academy',
    branch=branch,
    friend=friend,
    about=metrisis,
    me=me,
    times=metrisis.times_of(me.garmin) if me else [],
    trips=[one for one in outings_for() if one['kind'] == outings.MEASURE],
    calls=academy.runs_garmin(me),
    at=metrisis.next_day(here).strftime(TIME),
  )
