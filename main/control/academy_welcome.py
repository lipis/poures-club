"""The welcome of the Poures Academy: /academy/welcome/ (2027-01-01: "like 1 minute
presentation without the next button").

It plays by itself from the first second, for whoever is new and for friends from elsewhere:
who we are, each sport, the tennis tour, the clubs that we are friends with, who waits for them
and where we stand today. There is nothing to press but a pause, and the last scene stays. What it
says is what the page of the Academy (control/academy.py) and the one of the Slams say to
everybody, so nothing in it is written by hand that could get old. When we go out next is there
too, for whoever may know (outings.py).

A scene is a line in SCENES and a picture in academy/welcome.html. site/academy-welcome.ts has
the clock, and what moves is in academy-welcome.css."""

import flask

import academy_friends
import i18n
import slam_store
import teams

from i18n import gettext as _
from i18n import plural

from main import app
from .academy import COACHED
from .academy import MOTTO
from .academy import branch_or_404
from .academy import first_coach
from .academy import sports
from .academy import squad
from .academy_friends import people_of
from .academy_friends import shown as our_friends
from .academy_house import people_now
from .diplomas import academy_people
from .history import viewer
from .og import scene
from .og import scene_url
from .outings import outings_for
from .slam import current_slam

# (the picture, the seconds that it stays, and the ones that it has next to the friends of the
# Academy, who are there once there are any). One minute either way, and then the last one, for as
# long as they like.
SCENES = (
  ('hello', 7, 6),
  ('roof', 6, 6),
  ('tennis', 8, 7),
  ('tour', 9, 8),
  ('running', 7, 6),
  ('riding', 7, 6),
  ('snow', 7, 6),
  ('friends', None, 7),
  ('people', 9, 8),
  ('end', 0, 0),
)
# So many people or clubs by name, or they don't all fit on a small phone.
NAMES = 4


def scenes_of(has_friends):
  """[(the picture, its seconds)]."""
  rows = ((key, shared if has_friends else alone) for key, alone, shared in SCENES)
  return [(key, seconds) for key, seconds in rows if seconds is not None]


def slam_now():
  """The Slam that the header has, and how it goes: {name, state}, or None once it is over."""
  slam_db = current_slam()
  if not slam_db or slam_db.status == 'finished':
    return None
  states = {'open': 'Συμμετοχές ανοιχτές', 'draw': 'Κλήρωση τώρα'}
  return {'name': slam_db.name, 'state': _(states.get(slam_db.status, 'Σε εξέλιξη'))}


def totals(found):
  """Where we stand, all the sports together: (how many, of what). Nothing that is still none."""
  km = sum(entry.athlete.km or 0 for entry in found.entries)
  athletes, staff = len(found.everybody), len(academy_people())
  rows = [
    (athletes, plural(athletes, 'αθλητής', 'αθλητές')),
    (km, _('χλμ. όλοι μαζί')),
    (staff, _('στο επιτελείο')),
  ]
  return [row for row in rows if row[0]]


def friends_now():
  """(The clubs that we are friends with, [(how many, of what)] for the rest of it). Whoever links us
  with them is only a number, each of them once: the names are on the page of the Academy, for the
  crew."""
  clubs = (our_friends() or {}).get('clubs') or []
  links = {
    one['user'] or one['name'].casefold()
    for club in academy_friends.read()
    for one in people_of(club, None)
  }
  rows = [
    (len(clubs) if len(clubs) > NAMES else 0, plural(len(clubs), 'φιλικό club', 'φιλικά club')),
    (len(links), plural(len(links), 'εξωτερικός συνεργάτης', 'εξωτερικοί συνεργάτες')),
  ]
  return clubs[:NAMES], [row for row in rows if row[0]]


def who_waits(branch):
  """Who is there for them, next to whoever runs it (teams.Job): whoever coaches a sport, and then
  the team of the Academy itself, each of them once. Whoever hasn't signed yet is no news for
  everybody."""
  bosses = [user_db for user_db in (branch.owner, branch.tennis) if user_db]
  coaches = [first_coach(branch, sport) for sport in COACHED]
  jobs = [job for job in coaches if job and job.is_on and job.worker]
  jobs += people_now(teams.everything())
  known, found = {user_db.key for user_db in bosses}, []
  for job in jobs:
    if job.worker.key not in known:
      known.add(job.worker.key)
      found.append(job)
  return found[: NAMES - len(bosses)]


@app.route('/academy/welcome/')
def academy_welcome():
  branch, me = branch_or_404(), viewer()
  today = slam_store.today()
  found = squad(today, logs=False)
  friends, friends_count = friends_now()
  trips = [trip for trip in outings_for() if not trip['is_off']]
  return flask.render_template(
    'academy/welcome.html',
    html_class='tour-page',
    title='Καλώς ήρθες στην Poures Academy',
    description=i18n.gettext(MOTTO),
    og_image=scene_url('og_academy_welcome'),
    branch=branch,
    me=me,
    scenes=scenes_of(friends),
    motto=MOTTO,
    sports={sport['key']: sport for sport in sports(found, today)},
    slam=slam_now(),
    # The first time that we go out for each of them.
    trips={club: trip for trip in reversed(trips) for club in trip['about'].clubs},
    friends=friends,
    friends_count=friends_count,
    waiting=who_waits(branch),
    totals=totals(found),
    today=today,
  )


@app.route('/og/academy/welcome.jpg')
def og_academy_welcome():
  branch_or_404()
  return scene('welcome', 'Καλώς ήρθες!', 'Poures Academy', 'Τέσσερα σπορ, μία στέγη')
