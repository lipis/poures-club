"""Everything on Poures TV that builds up to the next cup (Lipis, 2026-12-31: "special segments for
the upcoming slams!"): the clock before its draw, a potato that knows who will win it, the board of
an airport with the cups of the year, what the potato writes home from their cities, and a few
questions. They come by chance, like all the other segments (tv_segments.py), and they have a show
together as well.

There is nothing in here that isn't on the page of the cup for everybody: when its draw is, and who
has said yes. Who plays whom, nobody knows before the draw, and the potato neither. A cup that isn't
on the site yet has a season and an excuse, and never a date."""

import flask

import clubs
from i18n import format_date
from i18n import gettext as _
from once import once
import seasons
import segments
import slam_store
import tv_desk

from .tv_segments import asked
from .tv_segments import question
from .tv_segments import quiz
from .tv_segments import scene_of
from .tv_segments import scenes
from .tv_segments import segment
from .tv_segments import TELLS
from .tv_shows import dice_of
from .tv_shows import has_a_page
from .tv_shows import show

# The questions about them, for their own show.
ABOUT_SLAMS = []
SEASONS = {
  'winter': 'Χειμώνας',
  'spring': 'Άνοιξη',
  'summer': 'Καλοκαίρι',
  'autumn': 'Φθινόπωρο',
}


@once
def waiting():
  """[(a cup that has a draw to come, slam_store.until() of it)], the next one first."""
  found = [
    (slam_db, slam_store.until(slam_db.draw_at))
    for slam_db in slam_store.real_slams()
    if slam_db.status == 'open'
  ]
  return sorted((one for one in found if one[1]), key=lambda one: one[1]['at'])


def ahead(viewer):
  """The cups of the next seasons that aren't on the site yet."""
  known = [slam_db.name for slam_db in slam_store.real_slams()]
  return segments.cups_ahead(viewer.today, known)


def place_of(slam_db):
  """Where it is, for the picture behind it: a season (seasons.SLAM_NAMES), or the arena of the
  Finals."""
  day = slam_store.local_date(slam_db.draw_at or slam_db.created)
  return seasons.FINALS if slam_db.finals_year else seasons.season(day)


def url_of_slam(slam_db):
  return flask.url_for('slam_view', ref=slam_db.ref)


@once
def going():
  """Who has said yes to the next one of waiting(), and still has a page."""
  return [db for db in slam_store.entrant_dbs(waiting()[0][0]) if has_a_page(db)]


###############################################################################
# The clock
###############################################################################
@segment('countdown', clubs.TENNIS, 'DRAW NIGHT', 'Μέχρι την κλήρωση')
def countdown(viewer, dice):
  """How long it is until the names come out of the hat."""
  if not waiting():
    return None
  slam_db, until = waiting()[0]
  number = dice.randrange(len(segments.WAITING))
  return dict(
    draw='countdown %s %d' % (slam_db.ref, number),
    url=url_of_slam(slam_db),
    name=slam_db.name,
    place=place_of(slam_db),
    until=until['stamp'],
    day=until['local'],
    going=going(),
    text=_(segments.WAITING[number]),
  )


###############################################################################
# The potato that knows
###############################################################################
@segment('oracle', clubs.TENNIS, 'THE ORACLE', 'Η πατάτα που ξέρει', tells=6)
def oracle(viewer, dice):
  """Who will win the next cup. It says somebody else every time, so it can't be wrong."""
  if not waiting():
    return None
  slam_db, _until = waiting()[0]
  found = going()
  if len(found) < 2:
    return None
  db = dice.choice(found)
  return dict(
    draw='oracle %s %s' % (slam_db.ref, db.key.id()),
    url=url_of_slam(slam_db),
    name=slam_db.name,
    db=db,
    faces=dice.sample(found, len(found)),
    text=_(dice.choice(segments.FORESEEN)),
  )


###############################################################################
# The airport
###############################################################################
def name_and_year(name):
  """«Wimblemash 2027» in two, because a small board has no room for the year."""
  words, _space, last = name.rpartition(' ')
  return dict(name=words, year=last) if words and last.isdigit() else dict(name=name, year='')


@segment('departures', clubs.TENNIS, 'DEPARTURES', 'Αναχωρήσεις')
def departures(viewer, dice):
  """The cups that are on their way, as the flights on the board. Those of the site have their date,
  and all the others are late, for a reason of their own."""
  rows = []
  for slam_db, until in waiting():
    at = until['local']
    is_last = (at.date() - viewer.today).days < 2
    rows.append(
      dict(
        name_and_year(slam_db.name),
        when='%s %s' % (format_date(at, 'tiny'), at.strftime('%H:%M')),
        status=_('Τελευταία κλήση') if is_last else _('Επιβίβαση'),
        is_on=True,
      )
    )
  for name, season in ahead(viewer):
    rows.append(
      dict(
        name_and_year(name),
        when=_(SEASONS[season]),
        status=_(segments.DELAYS[season]),
        is_on=False,
      )
    )
  if not rows:
    return None
  number = dice.randrange(len(segments.CALLS))
  return dict(
    draw='departures %d' % number,
    url=flask.url_for('slam_list'),
    rows=rows[: segments.BOARD],
    text=_(segments.CALLS[number]),
  )


###############################################################################
# What the potato writes home
###############################################################################
@segment('postcard', clubs.TENNIS, 'POSTCARD', 'Καρτ ποστάλ', tells=4)
def postcard(viewer, dice):
  """From the city of one of the next cups. It went early, to find a place at the front."""
  cups = ahead(viewer)
  if not cups:
    return None
  # From the first of them it writes more often.
  name, season = dice.choice([cups[0], *cups])
  trip = segments.TRIPS[season]
  number = dice.randrange(len(trip.lines))
  return dict(
    draw='postcard %s %d' % (season, number),
    url=flask.url_for('slam_list'),
    place=season,
    hat=seasons.LOOKS[season],
    city=_(trip.city),
    name=name,
    season=_(SEASONS[season]),
    text=_(trip.lines[number]),
  )


###############################################################################
# The questions
###############################################################################
def about_slams(times=1):
  """Puts a question on the list of all of them, and on that of their show."""

  def add(ask):
    ABOUT_SLAMS.append(ask)
    return question(times)(ask)

  return add


@about_slams(times=2)
def slam_riddle(viewer, dice):
  return asked(dice.choice(segments.SLAM_RIDDLES))


@about_slams()
def when_it_is(viewer, dice):
  """When the next draw is, for whoever wasn't listening."""
  if not waiting():
    return None
  slam_db, until = waiting()[0]
  at = until['local']
  right = '%s, %s' % (format_date(at, 'weekday'), at.strftime('%H:%M'))
  answers = [right, *map(_, dice.sample(segments.NEVER, segments.ANSWERS - 1))]
  dice.shuffle(answers)
  return (
    _('Πότε είναι η κλήρωση για το {slam};', slam=slam_db.name),
    answers,
    answers.index(right),
    _('Μην πεις ότι δεν το ήξερες.'),
  )


@about_slams()
def how_many_go(viewer, dice):
  """How many places there are in the Finals."""
  finals_db = next((slam_db for slam_db, _until in waiting() if slam_db.finals_year), None)
  if not finals_db:
    return None
  answers, right = segments.among_numbers(slam_store.default_count(finals_db), dice)
  return (
    _('Πόσοι παίζουν στο {slam};', slam=finals_db.name),
    list(map(str, answers)),
    right,
    _('Οι άλλοι κρατάνε τις πετσέτες.'),
  )


###############################################################################
# All together
###############################################################################
@show('slams', 'Έρχονται τα Slam', 'SLAM SEASON', 'trophy-fill')
def on_their_way(viewer):
  """The clock first, for as long as there is one."""
  dice = dice_of(viewer, 'slams')
  yield from scenes(viewer, dice, ('countdown', 'oracle', 'departures'))
  asked_now = tv_desk.is_on(tv_desk.SPOT, 'quiz') and quiz(viewer, dice, ABOUT_SLAMS)
  if asked_now:
    yield scene_of('quiz', dict(asked_now, tells=TELLS))
  yield from scenes(viewer, dice, ('postcard', 'postcard'))
