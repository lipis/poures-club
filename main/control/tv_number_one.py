"""The good life of whoever is No. 1, as ads on Poures TV: what they wear, what they drive, what
they give away and what they have on their feet.

These are the rich ones. The others are drawn, and these are filmed: a bottle, a car and a court
at night, whose lights come on one after the other (templates/tv/film.html). Only the pictures
are made up. The rest is what the ranking and the matches say: the car (pourcedes.py) has the Elo
of its driver for a name, and is as fast as they were with their first hundred wins.

The make is ours, like everything on it: a potato masher for a radiator, and a potato on top.
Nobody wins a real one, and the ad says so by itself. When the lights of the court come on, the
cars that No. 1 gives away turn out to be hardly bigger than a tennis ball. There is one for every
match that somebody lost to them, so nobody goes home with nothing.

The shoes have the name of whoever wears them, and one fry on the side. They are the loud ones:
one colour after the other, heavy letters and few words (tv-shoes.css). They say how many lost to
No. 1, for how many days they have been on top, and that a pair for every win is not enough.
"""

import flask

import clubs
from i18n import format_number
from i18n import gettext as _
from i18n import plural
import match_cache
import pourcedes

from .champ import picture_url
from .champ import saved
from .player import player_achievements
from .secret_page import public_pages
from .tv_spots import h2h_url
from .tv_spots import ME
from .tv_spots import ranked
from .tv_spots import score_of
from .tv_spots import spot

GARAGE = 'champ_page'
# What the ads of the shoes need, to be about somebody whom everybody runs after.
EXCUSES = 5  # matches that somebody lost to them
LONG = 30  # days on top
PAIRS = 30  # as many as there are on the wall


def number_one():
  """Whoever is on top of the ranking, or None before there is a ranking."""
  return next(iter(ranked()), None)


def results(user_db):
  """Every match of theirs, from the first one on: whether they won it, and against whom."""
  scores = [score_of(match_db, user_db.key) for match_db in match_cache.player_matches(user_db.key)]
  return [(mine > theirs, other_key) for mine, theirs, other_key, _diff in reversed(scores)]


def days_on_top(user_db):
  """All their days at No. 1, as their own page counts them (achievements.py)."""
  _badges, stats = player_achievements(user_db)
  return (stats or {}).get('days_at_no1', 0)


def page_of(user_db):
  return flask.url_for('player_profile', username=user_db.username)


def has_garage(user_db):
  """Whether they have a page with a garage (champ.py) that anybody may open."""
  return any(db.key == user_db.key and page == GARAGE for db, page in public_pages())


def garage_of(user_db):
  """Where the car and the small ones stand. Whoever has no garage has a profile."""
  return flask.url_for(GARAGE, _anchor='garage') if has_garage(user_db) else page_of(user_db)


def face_of(user_db):
  """Their photo from that page, or the one of their profile. None for whoever has neither: a
  robot sells no perfume."""
  file = saved() if has_garage(user_db) else None
  if file:
    return picture_url(file, 'face')
  return user_db.avatar_url_size(640) if user_db.has_photo() else None


@spot('perfume', clubs.TENNIS, 'No. 1', 'Ομορφιά', seconds=14)
def perfume(viewer):
  """No. 1, the scent of whoever is on top of the ranking."""
  top_db = number_one()
  if not top_db:
    return None
  why = (
    _('Το βλέπεις γιατί το φοράς ήδη.')
    if viewer.is_me(top_db)
    else _('Το βλέπεις γιατί δεν πωλείται. Κερδίζεται.')
  )
  return dict(
    near=viewer.near(top_db),
    url=page_of(top_db),
    why=why,
    news=_('No. 1 αυτή τη στιγμή: {name}', name=top_db.nickname),
    db=top_db,
    face=face_of(top_db),
  )


@spot('car', clubs.TENNIS, 'POURCEDES', 'Τέσσερις τροχοί', seconds=17)
def car(viewer):
  """What they drive. There is only one of it."""
  top_db = number_one()
  if not top_db:
    return None
  why = (
    _('Το βλέπεις γιατί τα κλειδιά τα έχεις εσύ.')
    if viewer.is_me(top_db)
    else _('Το βλέπεις γιατί δεν πωλείται. Βγήκε σε ένα κομμάτι.')
  )
  model = pourcedes.model(top_db.elo)
  return dict(
    pourcedes.papers([is_win for is_win, _other_key in results(top_db)]),
    near=viewer.near(top_db),
    url=garage_of(top_db),
    why=why,
    news=_('{car}: το αυτοκίνητο του No. 1', car='%s %s' % (pourcedes.MAKE, model)),
    db=top_db,
    make=pourcedes.MAKE,
    model=model,
  )


@spot('gift', clubs.TENNIS, 'CARS FOR ALL', 'Δώρο αυτοκίνητο', seconds=17)
def gift(viewer):
  """No. 1 gives cars away: to everybody who lost to them, one for every time."""
  top_db = number_one()
  if not top_db:
    return None
  given = [other_key for is_win, other_key in results(top_db) if is_win]
  if not given:
    return None
  is_top = viewer.is_me(top_db)
  mine = given.count(viewer.key) if viewer.is_player and not is_top else 0
  if is_top:
    why = _('Το βλέπεις γιατί τα κερνάς εσύ.')
  elif mine:
    why = _('Το βλέπεις γιατί έχεις ήδη {n} και χωράει κι άλλο.', n=mine)
  elif viewer.is_player:
    why = _('Το βλέπεις γιατί δεν έχεις κανένα ακόμα. Κανόνισε έναν αγώνα.')
  else:
    why = _('Το βλέπεις γιατί μόνο εδώ φεύγει με αυτοκίνητο όποιος χάνει.')
  return dict(
    near=ME if mine else viewer.near(top_db),
    url=h2h_url(viewer.player_db, top_db) if mine else garage_of(top_db),
    why=why,
    news=_('Το No. 1 χαρίζει αυτοκίνητα. Κλίμακα 1:43.'),
    db=top_db,
    given=len(given),
    mine=mine,
  )


###############################################################################
# The shoes. The make has their own name, as the shoes of the great have.
###############################################################################
def lost_to(top_db, viewer):
  """How many lost to them, and how many of those were whoever is watching."""
  lost = [other_key for is_win, other_key in results(top_db) if is_win]
  return len(lost), lost.count(viewer.key) if viewer.is_player and not viewer.is_me(top_db) else 0


def in_shoes(viewer, top_db, mine, texts, news, **show):
  """What the ads of the shoes have in common. texts: why whoever wears them sees it, and why
  everybody else does. Whoever has lost to them gets to all of their matches with a tap."""
  return dict(
    near=ME if mine else viewer.near(top_db),
    url=h2h_url(viewer.player_db, top_db) if mine else page_of(top_db),
    why=texts[0] if viewer.is_me(top_db) else texts[1],
    news=news,
    db=top_db,
    mine=mine,
    **show,
  )


@spot('shoes', clubs.TENNIS, 'JUST FRY IT', 'Τα παπούτσια', seconds=17)
def shoes(viewer):
  """Everybody who lost to No. 1 has said what it was. It was something else."""
  top_db = number_one()
  lost, mine = lost_to(top_db, viewer) if top_db else (0, 0)
  if lost < EXCUSES:
    return None
  texts = (
    _('Το βλέπεις γιατί τα φοράς ήδη.'),
    _('Το βλέπεις γιατί στο νούμερό σου δεν βγαίνουν.'),
  )
  news = _('Τα παπούτσια του No. 1. Βγαίνουν σε ένα νούμερο: το 1.')
  return in_shoes(viewer, top_db, mine, texts, news, lost=lost)


@spot('prints', clubs.TENNIS, 'FOLLOW ME', 'Στο χώμα', seconds=16)
def prints(viewer):
  """What the rest of the ranking sees of No. 1, and for how many days."""
  top_db = number_one()
  days = days_on_top(top_db) if top_db else 0
  if days < LONG:
    return None
  place = viewer.player_db.place if viewer.is_player else None
  if place:
    seat = _('Το βλέπεις γιατί είσαι στο #{n}. Από εκεί φαίνεται καλά.', n=place)
  else:
    seat = _('Το βλέπεις γιατί από τον καναπέ φαίνεται καλύτερα.')
  texts = (_('Το βλέπεις γιατί εσύ δεν το έχεις δει ποτέ από πίσω.'), seat)
  news = _('{n} μέρες στο No. 1.', n=format_number(days))
  return in_shoes(viewer, top_db, 0, texts, news, days=days)


@spot('closet', clubs.TENNIS, 'NOTHING TO WEAR', 'Η ντουλάπα', seconds=16)
def closet(viewer):
  """A pair for every match that they have won. And still."""
  top_db = number_one()
  won, mine = lost_to(top_db, viewer) if top_db else (0, 0)
  if won < PAIRS:
    return None
  if mine:
    paid = plural(
      mine,
      'Το βλέπεις γιατί το ένα από αυτά το κέρασες εσύ.',
      'Το βλέπεις γιατί τα {n} από αυτά τα κέρασες εσύ.',
    ).format(n=mine)
  else:
    paid = _('Το βλέπεις γιατί και η δική σου είναι γεμάτη και δεν έχεις τι να βάλεις.')
  texts = (_('Το βλέπεις γιατί κάτι θα βρεις να βάλεις. Βάλε τα άσπρα.'), paid)
  news = _('{n} νίκες, {n} ζευγάρια, και δεν έχει τι να βάλει', n=won)
  return in_shoes(viewer, top_db, mine, texts, news, won=won)
