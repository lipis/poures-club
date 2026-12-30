"""The works of art on Poures TV (paintings.py): a picture that comes out of nowhere, stays for a
while and has nothing to do with us. Every ad here says why it is on, and these say that there
is no reason at all.

There is one at the end of every second break (site/tv-programme.ts), and none comes again before
all the others have been on: a TV can be on in the living room all evening. A few of them have a
show together, and next to a live match one is an ad like the rest. It begins from so close that
whoever is at the table can guess which one it is, and then the camera goes back until all of it
is on the wall, with its label (site/tv-gallery.ts).

The first one is ours: a canvas whose strokes change places in front of whoever watches, from a
potato as we paint it to one in the manner of Picasso (picasso.py). Nothing of his own is on, and
nothing may be (paintings.py)."""

import random

from i18n import gettext as _
import paintings
import picasso
import road
import seasons

from .tv_shows import dice_of
from .tv_shows import Scene
from .tv_shows import show
from .tv_spots import KINDS
from .tv_spots import ready
from .tv_spots import REST
from .tv_spots import spot

NAME = 'painting'
SECONDS = 25
SOME = 4  # paintings in the show, after ours
# The one that nobody can see for the phones in front of it.
CROWDED = 'mona'
PHONES = [road.FANS.index('phone')] * 4
# Our canvas: which picture of picasso.py, for how many seconds, and what the label says of it.
WAYS = (
  ('box', 2.2, '{n} πινελιές, πάντα οι ίδιες.'),
  ('ours', 4.4, 'Όπως τη ζωγραφίζουμε εμείς.'),
  ('his', 6, 'Όπως θα τη ζωγράφιζε εκείνος.'),
  ('blue', 4.2, 'Η μπλε της περίοδος.'),
  ('rose', 4.2, 'Η ροζ της περίοδος.'),
  ('facets', 5, 'Από παντού μαζί.'),
  ('few', 5, 'Με τρεις πινελιές.'),
  ('dove', 6, 'Και μετά πέταξε.'),
)
SHORT = 6  # of them, for as long as one work of art is on


def why():
  return _('Το βλέπεις χωρίς κανέναν λόγο.')


def ours(ways=WAYS):
  """The potato, once for every period that it went through."""
  return {
    'canvas': {
      'paints': picasso.PAINTS,
      'pictures': [picasso.PICTURES[key] for key, _seconds, _line in ways],
      'seconds': [seconds for _key, seconds, _line in ways],
    },
    'ratio': 1,
    'painter': _('Με τον τρόπο του Picasso'),
    'name': _('Πατάτα σε λάδι'),
    'when': '2026, Poures Club',
    'lines': [_(line, n=picasso.STROKES) for _key, _seconds, line in ways],
  }


def hung(one):
  """A painting of paintings.py, with its label."""
  wide, high = one.size
  year = _('γύρω στο {year}', year=one.year) if one.about else str(one.year)
  return {
    'picture': '/p/img/art/' + one.key,
    'size': one.size,
    'small': round(wide * paintings.SMALL / max(one.size)),
    'ratio': round(wide / high, 4),
    'at': one.at,
    'painter': _(one.painter),
    'name': _(one.title),
    'when': ', '.join(filter(None, (year, _(one.where) if one.where else ''))),
    'lines': [_(one.line)],
    'fans': PHONES if one.key == CROWDED else (),
  }


def on_the_wall(viewer):
  return paintings.on_show(viewer.in_crew, bool(seasons.new_year(viewer.today)))


@show('gallery', 'Άσχετο', 'OFF TOPIC', 'palette-fill')
def gallery(viewer):
  """Ours, and then a few of the others, not the same ones every day."""
  yield Scene('spot', sum(way[1] for way in WAYS), '', why(), dict(ours(), spot=NAME))
  for one in dice_of(viewer, 'gallery').sample(on_the_wall(viewer), SOME):
    yield Scene('spot', SECONDS, '', why(), dict(hung(one), spot=NAME))


@spot(NAME, None, 'ART', 'Άσχετο', seconds=SECONDS)
def painting(viewer):
  """Any of them. Ours comes as often as five others together."""
  one = random.choice([None] * 5 + on_the_wall(viewer))
  return about(hung(one) if one else ours(WAYS[:SHORT]))


def about(what):
  return dict(what, near=REST, url='', why=why(), news='')


def pictures(viewer):
  """All of them as ads, ours first, for the breaks between the shows."""
  [kind] = [kind for kind in KINDS if kind.name == NAME]
  shown = [ours(WAYS[:SHORT]), *map(hung, on_the_wall(viewer))]
  return [ready(kind, about(what)) for what in shown]
