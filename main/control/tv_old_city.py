"""The last night of the year in old Manhattan, on Poures TV (old_city.py has the words): the boy
who shouts the headlines of 1862, a lamp for every year of the club, and a telegram from the old
year to the new one.

1. It is there for one evening, and nobody has to take it down: without it (is_out()) there is no
   ad, no show and no line of this.
2. It is on every channel with a programme. The two shows go round between all the others
   (tv_guide.with_the_paper) in the place of the news at eight, the ads are among the loud ones,
   and what the boy shouts is the first thing along the bottom.
3. Whoever may hear of a night of the Poker club (tv_reunion.tonight) gets the news about that as
   well, two of every three, and the old gang as it steps out of the fog: as many hats as there
   are chairs taken, and never whose. For anybody else it is a New Year's Eve and nothing more, and
   so it is for all of us again once somebody has dealt.

The looks are in tv-old-city.css and what they share in tv/old_city.html."""

from datetime import datetime
import random

import flask

import clubs
from i18n import get_lang
import old_city

from . import tv_spots
from .tv_build_up import counted
from .tv_reunion import tonight
from .tv_shows import as_scene
from .tv_shows import from_spot
from .tv_shows import show
from .tv_spots import NIGHT
from .tv_spots import spot

NAMES = ('gazette', 'lamps', 'telegram', 'gang')
SHOUTS = 'EXTRA! EXTRA!'
PAGES = 4  # in one show
LINES = 3  # along the bottom
LAMPS = 25
GANG = range(2, 13)  # so many fit on a street. One of them alone would be somebody.


def is_out():
  """Whether it is that evening."""
  return old_city.is_on(datetime.utcnow())


def is_new(viewer):
  """Whether the year has changed here."""
  return viewer.today.year >= old_city.YEAR


def in_words(said, night=None):
  """In the language of the page."""
  return said[get_lang()].format(**about_the(night))


def about_the(night):
  return {'year': night.year, 'hour': night.hour} if night else {}


def front_pages(viewer, count, dice=random):
  """That many of them, and no two the same."""
  night = tonight(viewer)
  ours = old_city.true_now(old_city.FOR_US, is_new(viewer)) if night else []
  theirs = old_city.true_now(old_city.FOR_ALL, is_new(viewer))
  for pile in (ours, theirs):
    dice.shuffle(pile)
  found = []
  while len(found) < count and (ours or theirs):
    is_ours = ours and (len(found) % 3 < 2 or not theirs)
    found.append((ours if is_ours else theirs).pop())
  return found


def about(viewer, name, said, url='', **shown):
  """What every ad of the old city has. The city speaks English, and `said` is what it says in
  the language of whoever watches."""
  told = in_words(said, tonight(viewer))
  return dict(
    near=NIGHT,
    url=url,
    why=in_words(old_city.WHY[name]),
    news=told,
    said='' if get_lang() == 'en' else told,
    dateline=old_city.dateline(is_new(viewer)),
    is_new=is_new(viewer),
    **shown,
  )


def printed(viewer, page):
  """A front page, as an ad."""
  night = tonight(viewer)
  return about(
    viewer,
    'gazette',
    page.said,
    flask.url_for('club_poker') if page in old_city.FOR_US else '',
    paper=old_city.PAPER,
    shouts=SHOUTS,
    **{name: getattr(page, name).format(**about_the(night)) for name in ('over', 'head', 'under')},
  )


###############################################################################
# The ads
###############################################################################
@spot('gazette', None, 'EXTRA! EXTRA!', 'Έκτακτο παράρτημα', seconds=12)
def gazette(viewer):
  return printed(viewer, *front_pages(viewer, 1)) if is_out() else None


@spot('lamps', None, 'GASLIGHT', 'Ένα φανάρι για κάθε χρόνο', seconds=14)
def lamps(viewer):
  """One for every year since the first one. The last of them is lit when the year changes."""
  if not is_out():
    return None
  said = old_city.LIT if is_new(viewer) else old_city.UNLIT
  return about(viewer, 'lamps', said, flask.url_for('history'), lamps=LAMPS, year=old_city.YEAR)


@spot('telegram', None, 'TELEGRAM', 'Τηλεγράφημα', seconds=12)
def telegram(viewer):
  if not is_out():
    return None
  wires = old_city.true_now(old_city.WIRES, is_new(viewer))
  if tonight(viewer):
    wires.append(old_city.TO_THE_GANG)
  return wired(viewer, random.choice(wires))


def wired(viewer, wire):
  url = flask.url_for('club_poker') if wire is old_city.TO_THE_GANG else ''
  return about(viewer, 'telegram', wire.said, url, wire=wire, office=old_city.OFFICE)


@spot('gang', clubs.POKER, 'THE OLD GANG', 'Η παλιά συμμορία', seconds=14)
def gang(viewer):
  """They come out of the fog, and there are as many as have said that they do."""
  night, count = counted(viewer) if is_out() else (None, None)
  if not night or count.called not in GANG:
    return None
  said = {lang: line.replace('{count}', str(count.called)) for lang, line in old_city.HATS.items()}
  return about(viewer, 'gang', said, flask.url_for('club_poker'), hats=count.called, night=night)


###############################################################################
# The shows
###############################################################################
def scenes(viewer, name, found):
  kind = next(kind for kind in tv_spots.KINDS if kind.name == name)
  return [as_scene(tv_spots.ready(kind, one)) for one in found]


@show('gazette', 'Έκτακτο παράρτημα', 'EXTRA!', 'newspaper')
def edition(viewer):
  """Some front pages, one after the other."""
  if is_out():
    yield from scenes(
      viewer, 'gazette', [printed(viewer, one) for one in front_pages(viewer, PAGES)]
    )


@show('gaslight', 'Κάτω από το φανάρι', 'GASLIGHT', 'lamp-fill')
def gaslight(viewer):
  """Whoever is out on the street tonight."""
  if is_out():
    for name in ('gang', 'telegram', 'gazette', 'lamps'):
      yield from from_spot(name, viewer)


def along_the_bottom(viewer):
  """What the boy shouts, before anything else that the ticker has."""
  if not is_out():
    return []
  night = tonight(viewer)
  return [(SHOUTS, in_words(page.said, night)) for page in front_pages(viewer, LINES)]
