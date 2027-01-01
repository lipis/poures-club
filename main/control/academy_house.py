"""Who the Poures Academy is, for everybody who asks (academy.py).

1. /academy/team/ has whoever runs it on top, then whoever has one of its sports, and under them
   the team of the Academy itself: the coaches, whoever trains with the athletes and the office
   (teams.house). Its owner hires them at /academy/staff/. Everybody else of the staff is at the
   end of it: whoever has the diploma or sits in the box of a player.
2. Whoever is in that team can leave it there by themselves, as they can leave a box.
3. /academy/press/ is for whoever writes about it: the news, the numbers, the logo and whom to
   ask. Nobody writes the news: they are worked out of what has been signed, so all of it is true.
   What the management has to say is what is on the blackboard (blackboard.py). Somebody in the
   office with the press for a job is whom to ask, and until there is one it is the owner.

They are there while the Academy has a branch, and have nobody by name but whoever runs it and
its staff."""

import collections
from datetime import datetime
from functools import partial

import flask

import clubs
import diplomas
import garmin_club
import i18n
import slam_store
import teams

from i18n import gettext as _
from i18n import plural

from main import app
from .academy import branch_or_404
from .academy import COACHED
from .academy import first_coach
from .academy import picture_url
from .academy import squad
from .blackboard import shown
from .diplomas import academy_people
from .history import viewer
from .og import scene
from .og import scene_url
from .team import hears_of
from .team import is_me
from .team import TeamTapForm

MOST = 12  # pieces of news

# The pages of the Academy that are for everybody.
Room = collections.namedtuple('Room', 'endpoint icon name')
ROOMS = [
  Room('academy_home', 'house-door', 'Η Academy'),
  Room('academy_team', 'people', 'Η ομάδα'),
  Room('academy_press', 'newspaper', 'Τύπος'),
]
app.jinja_env.globals.update(academy_rooms=ROOMS)

# What happened to somebody, and on which day. kind: 'joined', 'left' or 'diploma'. who: their
# account. what: the teams.Job, or the model.Diploma.
News = collections.namedtuple('News', 'day kind who what')


def people_now(everything):
  """The team of the Academy, as its page has it: whoever does the same next to each other."""
  order = list(teams.ROLE)
  return sorted(
    (job for job in teams.house(everything) if hears_of(job.worker)),
    key=lambda job: (order.index(job.role.key), clubs.KEYS.index(job.sport), job.periods[-1].since),
  )


@app.route('/academy/team/')
def academy_team():
  branch, me = branch_or_404(), viewer()
  house = people_now(teams.everything())
  ours = {job.worker.key for job in house}
  return flask.render_template(
    'academy/team.html',
    html_class='academy-page',
    title='Η ομάδα της Academy',
    description=_(
      'Ποιος τρέχει την Poures Academy, ποιοι προπονούν και ποιοι είναι στο επιτελείο.'
    ),
    og_image=scene_url('og_academy_team'),
    branch=branch,
    coaches=[job for job in map(partial(first_coach, branch), COACHED) if job],
    groups=[
      (title, [job for job in house if job.role.key in keys], teams.ROLE[keys[0]])
      for title, keys in teams.GROUPS
    ],
    people=[one for one in academy_people() if one.worker.key not in ours],
    hires=diplomas.signs(me),
    is_me=is_me,
    tap=TeamTapForm(),
  )


@app.route('/og/academy/team.jpg')
def og_academy_team():
  branch_or_404()
  line = 'Κάποιος φωνάζει, κάποιος μετράει κάμψεις και κάποιος λέει «ουδέν σχόλιο».'
  return scene('team', 'Η ομάδα', 'Poures Academy', line)


def news_of(everything, today):
  """The last ones first. Whoever is hired and gets the diploma with the same signature is one
  piece of news, and that somebody has left is none after a week, as with the boxes."""
  house = people_now(everything)
  found = [News(job.periods[-1].since, 'joined', job.worker, job) for job in house]
  here = {job.worker.key for job in house}
  over = [job for job in everything if job.db.for_academy and job.worker]
  found += [
    News(job.periods[-1].until, 'left', job.worker, job)
    for job in teams.farewells(over, today)
    if job.worker.key not in here
  ]
  joined = {(one.who.key, one.day) for one in found if one.kind == 'joined'}
  now = datetime.utcnow()
  for one in academy_people():
    if diplomas.known(one.paper, now) == diplomas.DONE:
      day = max(one.paper.signed, one.paper.given)
      if (one.worker.key, day) not in joined:
        found.append(News(day, 'diploma', one.worker, one.paper))
  found = [one for one in found if hears_of(one.who)]
  return sorted(found, key=lambda one: one.day, reverse=True)[:MOST]


def numbers(found, house):
  """[(how many, of what)], without whatever there is none of. found: control.academy.squad()."""
  runners, riders = (len(found.members[club]) for club in garmin_club.RECORDS)
  km = sum(entry.athlete.km or 0 for entry in found.entries)
  papers = len(diplomas.numbers())
  rows = [
    (runners, plural(runners, 'δρομέας', 'δρομείς')),
    (riders, plural(riders, 'ποδηλάτης', 'ποδηλάτες')),
    (km, _('χλμ. όλοι μαζί')),
    (len(house), _('στην ομάδα μας')),
    (papers, plural(papers, 'δίπλωμα', 'διπλώματα')),
  ]
  return [(i18n.format_number(count), what) for count, what in rows if count]


@app.route('/academy/press/')
def academy_press():
  branch = branch_or_404()
  today, everything = slam_store.today(), teams.everything()
  house = people_now(everything)
  board = shown()
  return flask.render_template(
    'academy/press.html',
    html_class='academy-page',
    title='Academy: τύπος',
    description=_('Τα νέα της Poures Academy, οι αριθμοί, το σήμα της και ποιος απαντάει.'),
    og_image=scene_url('og_academy_press'),
    branch=branch,
    news=news_of(everything, today),
    says=board if board and board['line'] else None,
    numbers=numbers(squad(today, logs=False), house),
    officers=[job for job in house if job.role.key == 'press'],
    picture=picture_url(),
  )


@app.route('/og/academy/press.jpg')
def og_academy_press():
  branch_or_404()
  line = 'Γράφεις για εμάς; Εδώ είναι όλα. Οι δικαιολογίες δίνονται χωριστά.'
  return scene('press', 'Γραφείο τύπου', 'Poures Academy', line)
