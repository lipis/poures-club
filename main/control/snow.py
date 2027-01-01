"""The page of Snow, the club for whoever skis and whoever snowboards: one for the two of them.

No watch counts anything there, so the page has whoever is in it, each of them on a chair of the
lift, and the next time that we go (outings.py). Each mountain has a page of its own
(control/mountain.py). What the Academy has for the snow is there too:
who says when we go, and who teaches it (control/academy.py)."""

import flask

import academy_store
import clubs
import config
import i18n

from i18n import gettext as _

from main import app
from .academy import first_coach
from .history import club_owners
from .history import garmin_members


@app.route('/clubs/snow/')
def club_snow():
  member_dbs = clubs.member_order(garmin_members(clubs.SNOW), clubs.SNOW)
  branch = academy_store.branch()
  return flask.render_template(
    'club_snow.html',
    html_class='clubs-page',
    title='Χιόνι',
    share_title=i18n.gettext('Χιόνι: σκι και snowboard | {brand}', brand=config.BRAND_NAME),
    description=_('Το club των Πουρέδων για το χιόνι, με δύο σανίδες ή με μία.'),
    og_image=flask.url_for('og_snow', v=len(member_dbs)),
    og_image_alt=_(
      'Μια πλαγιά με φρέσκο χιόνι το βράδυ, με τα ίχνη από ένα σκι και ένα snowboard.'
    ),
    members=member_dbs,
    owner=club_owners().get('snow'),
    branch=branch,
    coach=first_coach(branch, clubs.SNOW) if branch else None,
  )
