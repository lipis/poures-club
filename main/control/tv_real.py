"""The real news on Poures TV (real_life.py): between everything that is ours, or a joke, now and
then something that has really happened. Somebody has won the title again, a record is gone, a
cup begins in so many days.

They come on as two of the ads (tv_spots.py), one from what our clubs do and one from the rest of
the world. So they have their turn among the others, and a switch each in the control room. The
clubs of whoever watches come first, and none comes twice on the same screen before all of them
have been on: the browser says which ones it has had (site/tv.ts). The news at eight have one of
each (tv_shows.news()), and the closest ones to today run along the bottom.

Wherever one of them is, the mark is on it: REAL LIFE, the same for everybody, in the same blue,
with its tick, and across the whole picture as on a photo that is somebody else's. Nothing else on
the channel may wear it. The words next to it say it in the language of whoever watches, and a tap
opens the page that it is from."""

import random

import clubs
from i18n import format_date
from i18n import format_number
from i18n import get_lang
from i18n import gettext as _
from i18n import plural
import real_life
import tv_desk

from .tv_spots import KINDS
from .tv_spots import ready
from .tv_spots import spot

MARK = 'REAL LIFE'
OURS, WORLD = NAMES = ('real', 'world')
SECONDS = 14
LINES = 4  # of them, along the bottom
CLUBS = {key: (icon, name) for key, icon, name in clubs.CLUBS}


def in_words(what):
  return what[get_lang()] if isinstance(what, dict) else what


def on_air(viewer, name):
  return real_life.on_air(viewer.today, viewer.clubs, are_ours=name == OURS)


def figure(one, today):
  """(what one reads from the other end of the room, what it is a number of)."""
  if one.big is None:
    left = (one.day - today).days
    return str(left), plural(left, 'μέρα έμεινε', 'μέρες έμειναν')
  big = format_number(one.big) if isinstance(one.big, int) else in_words(one.big)
  return big, in_words(one.unit)


def width_of(big):
  """About how many figures wide it is, for the size that it is written in (tv-real.css)."""
  return round(sum(0.45 if letter in ':.,/ ' else 1 for letter in big.replace('\u2002', ' ')), 2)


def about(one, viewer):
  if real_life.is_coming(one):
    says = _('Θα γίνει στ’ αλήθεια')
    why = _('Το βλέπεις γιατί θα γίνει στ’ αλήθεια. Το διαβάσαμε στο {site}.', site=one.site)
  else:
    says = _('Έγινε στ’ αλήθεια')
    why = _('Το βλέπεις γιατί έγινε στ’ αλήθεια. Το διαβάσαμε στο {site}.', site=one.site)
  icon, club = CLUBS.get(one.club, ('', ''))
  big, unit = figure(one, viewer.today)
  return dict(
    near=viewer.near(club=one.club),
    url=one.url,
    why=why,
    news='%s: %s' % (MARK, in_words(one.head)),
    item=one.key,
    mark=MARK,
    says=says,
    icon=icon,
    club=club,
    big=big,
    wide=width_of(big),
    unit=unit,
    day=one.day,
    place=in_words(one.place),
    head=in_words(one.head),
    line=in_words(one.line),
    site=one.site,
  )


def next_one(viewer, name):
  """The one whose turn it is on this screen. A page that has just opened has had none, and begins
  with any of them."""
  found = on_air(viewer, name)
  if not viewer.had:
    random.shuffle(found)
  return about(real_life.turn(found, viewer.had, viewer.clubs), viewer) if found else None


@spot(OURS, None, MARK, 'Στην πραγματική ζωή', seconds=SECONDS)
def real(viewer):
  """Tennis, chess, running and whatever else our clubs do, by the ones who do it for a living."""
  return next_one(viewer, OURS)


@spot(WORLD, None, MARK, 'Στον υπόλοιπο κόσμο', seconds=SECONDS)
def world(viewer):
  return next_one(viewer, WORLD)


def switched_on():
  """The names of the two that nobody has taken off the air."""
  return [name for name in NAMES if tv_desk.is_on(tv_desk.SPOT, name)]


def on_the_news(viewer):
  """One of each for the news at eight, the same ones all evening."""
  names = switched_on()
  for kind in KINDS:
    found = on_air(viewer, kind.name) if kind.name in names else []
    if found:
      yield ready(kind, about(real_life.of_the_day(found, viewer.today), viewer))


def along_the_bottom(viewer):
  """[(the mark, the line)] of the ones that are closest to today."""
  found = [one for name in switched_on() for one in on_air(viewer, name)]
  found.sort(key=lambda one: abs((one.day - viewer.today).days))
  lines = []
  for one in found[:LINES]:
    when = '%s: ' % format_date(one.day, 'day') if real_life.is_coming(one) else ''
    lines.append((MARK, when + in_words(one.head)))
  return lines
