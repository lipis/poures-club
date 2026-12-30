"""The public figures on Poures TV (Lipis, 2026-12-30: "also add the featured pages in tv",
"especially the poures public figures"). Whoever of us has a page of their own and has made it
public is on a billboard over a street at night, as an ad and in a show, and a tap opens the
page. In the show some of the legends come after them, those whose photo opens their page in the
tour as well.

On the billboard is the picture that a link to the page has in a chat, so the page says there
what it wants to. One that isn't public is not on it, and nothing here says that there is more. One
that stops being public goes off the air in some seconds (tv_programme.pulse())."""

import random

import flask

import clubs
import legends
import road
from i18n import gettext as _

from .dj import on_stage
from .hidden_page import share_image
from .hidden_page import TRIBUTE_CLUBS
from .radio import on_the_wall
from .secret_page import key_of
from .secret_page import public_pages
from .tour import RIVAL_PAGES
from .tv_shows import dice_of
from .tv_shows import name_of
from .tv_shows import Scene
from .tv_shows import show
from .tv_spots import spot

GUESTS = 2  # legends in one show
# Whoever goes by another name on their page: here too, and nothing says who it is.
NAMES = {'dj_page': on_stage, 'radio_page': on_the_wall}
# The crowd in front of it, from the left to the right.
CROWD = 'phone arms heart phone scarf phone arms horn phone heart bell phone arms phone'.split()
FANS = [road.FANS.index(one) for one in CROWD]


def lines():
  """What a star says to a crowd: nothing about anybody."""
  return [
    _('Αυτόγραφα μετά τις οκτώ.'),
    _('Για φωτογραφίες, σχηματίστε ουρά.'),
    _('Η διασημότητα θέλει θυσίες. Και καλό φωτισμό.'),
    _('Οι θαυμαστές περιμένουν απ’ έξω. Είναι πατάτες.'),
  ]


def billboard(user_db, endpoint, line):
  """One of us, with what is on the page's own picture."""
  return {
    'picture': share_image(key_of(endpoint)),
    'top': _('Δημόσιο πρόσωπο'),
    'name': NAMES[endpoint]() if endpoint in NAMES else name_of(user_db),
    'text': line,
    'is_ours': True,
    'fans': FANS,
  }


def guest(key):
  """A legend. Whoever took the photo is named under it."""
  one = legends.ALL[key]
  return {
    'picture': flask.url_for('og_legend', key=key),
    'top': _('Από τον έξω κόσμο'),
    'name': one.name,
    'text': _(one.line),
    'photo': one.photos[0],
    'fans': FANS,
  }


def on_air(what, url, seconds):
  return Scene('spot', seconds, url, in_one_line(what), dict(what, spot='figure'))


def in_one_line(what):
  return '%s: %s' % (what['name'], what['text'])


@show('figures', 'Δημόσια πρόσωπα', 'PUBLIC FIGURES', 'patch-check-fill')
def figures(viewer):
  """Ours first, all of them, and then some of the legends."""
  dice, pages, said = dice_of(viewer, 'figures'), public_pages(), lines()
  dice.shuffle(pages)
  dice.shuffle(said)
  for number, (user_db, endpoint) in enumerate(pages):
    what = billboard(user_db, endpoint, said[number % len(said)])
    yield on_air(what, flask.url_for(endpoint), 12)
  # Of poker nobody outside hears.
  hears = lambda key: viewer.in_crew or TRIBUTE_CLUBS.get(key) not in clubs.CLOSED
  for key in dice.sample([key for key in RIVAL_PAGES.values() if hears(key)], GUESTS):
    yield on_air(guest(key), flask.url_for('legend', key=key), 10)


@spot('figure', None, 'PUBLIC FIGURE', 'Δημόσια πρόσωπα')
def figure(viewer):
  """One of ours: whoever is watching, if they are one, or else anybody."""
  pages = public_pages()
  mine = [page for page in pages if viewer.is_me(page[0])]
  if not pages:
    return None
  user_db, endpoint = random.choice(mine or pages)
  what = billboard(user_db, endpoint, random.choice(lines()))
  why = _('Το βλέπεις γιατί η διασημότητα θέλει κοινό.')
  if mine:
    why = _('Το βλέπεις γιατί είσαι δημόσιο πρόσωπο. Χαμογέλα.')
  return dict(
    what,
    near=viewer.near(user_db),
    url=flask.url_for(endpoint),
    why=why,
    news=in_one_line(what),
  )
