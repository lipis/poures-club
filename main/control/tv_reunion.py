"""A night of the Poker club on Poures TV, for as long as it is ahead (Lipis, 2026-12-31: "it's
all about poker today", "without the actual people", "potential players", "wsop style"). The
table, the hours, the house, who might sit down, what they post about it, what the papers have
heard, and the door for whoever wants to knock. The words are in poker_promo.py.

1. All of us see them. A visitor hears nothing of poker, here either (viewer.in_crew).
2. There are only characters in them (poker_persona.py), and they are drawn by lot out of all of
   the club's. Nobody asks the night who is coming, so none of this can say it. The house is
   there by the name that all of us call it (Lipis, the same day), without anything that says
   where it stands or who else lives in it, and there is no money.
3. They begin a day before the first hand and go on until somebody deals it (Lipis, the same day:
   "for all, until it starts"). Whoever has the night itself on their TV (control/poker_tv.py)
   has it instead of these, and only they hear what time it begins there.

Three of every four ads are about it (tv_spots.LOUD), and the two big channels and New York have
the trailer. What the city around it has to say is in tv_new_york.py, and what everybody has
said about coming, in the last hours, in tv_build_up.py."""

import collections
from datetime import datetime
from datetime import timedelta
import random

import flask
from google.appengine.api import memcache

import clubs
import config
from i18n import gettext as _
from once import once
import poker_cast
import poker_house
import poker_persona
import poker_promo
import poker_store
from poker_tv import EVE  # the module's name would hide control/poker_tv.py (control/__init__.py)
from poker_tv import LATE

from .poker import wears_lights
from .poker_tv import times_of
from .tv_shows import film
from .tv_shows import from_spot
from .tv_shows import persona_url
from .tv_shows import show
from .tv_shows import the_gang
from .tv_spots import NIGHT
from .tv_spots import spot

AHEAD = timedelta(days=1)
GANG_KEPT = 10 * 60  # seconds
SEATS, RUNNERS, CHIRPS, SELFIES = 10, 3, 3, 2

# year: the one in its name (poker_store.SPECIALS). hour: of the first hand, as everybody here
# reads it. until: the same moment for the clock.
# is_late: that has passed. opens: when it is on TV, for whoever has it there and until it is, or
# ''. hours: its schedule. house: where it is (poker_house.House), or None.
Night = collections.namedtuple('Night', 'year hour until is_late opens hours house')


@once
def tonight(viewer):
  """The night that everybody talks about, as whoever watches may hear of it, or None."""
  night_db = poker_store.special_night() if viewer.in_crew else None
  if not night_db or not night_db.official or night_db.tournament or night_db.status != 'open':
    return None
  times, now = times_of(night_db), datetime.utcnow()
  opens = times.midnight - EVE
  # A host who is late is still coming, for a while. Once they said the word it has begun.
  if night_db.began or not times.starts - AHEAD <= now < times.starts + LATE:
    return None
  user_db = viewer.user_db
  at_home = poker_store.can_watch(user_db, night_db) and not poker_store.at_table(user_db, night_db)
  hours = poker_promo.hours(times.midnight, times.starts, opens if at_home else None)
  house = house_of(night_db)
  return Night(
    night_db.year,
    clock(times.starts),
    times.starts.isoformat() + 'Z',
    now >= times.starts,
    clock(opens) if at_home and now < opens else '',
    [hour._replace(at=clock(hour.at)) for hour in hours],
    house and house._replace(kids=False, photo=''),
  )


def house_of(night_db):
  """The place that it is at, or None when it is nobody's. This close to it, no word from the
  host means that it is at theirs, like any other night (poker_store.place_name())."""
  if poker_store.place_by(night_db):
    host_db = night_db.user_key.get()
    return poker_house.of(host_db) if poker_store.can_host(host_db) else None
  return poker_house.at(night_db)


def clock(at):
  return poker_store.to_local(at).strftime('%H:%M')


def gang():
  """All the characters of the club with their Elo and their place, and nothing about whoever
  they are. Every TV asks for some of them every few minutes."""
  key = 'tv:gang:%s' % config.CURRENT_VERSION_ID
  found = memcache.get(key)
  if found is None:
    found = [(one.persona.key, one.elo, one.place) for one in the_gang()]
    memcache.set(key, found, time=GANG_KEPT)
  return [
    poker_persona.Player(poker_cast.BY_KEY[name], elo, place, None, None)
    for name, elo, place in found
  ]


def some_of_them(count):
  """That many of the characters by lot, and none when the club has fewer than that."""
  found = gang()
  return random.sample(found, count) if len(found) >= count else []


def about(night, why, news, url='', **shown):
  return dict(
    near=NIGHT, url=url or flask.url_for('club_poker'), why=why, news=news, night=night, **shown
  )


###############################################################################
# The night
###############################################################################
@spot('reunion', clubs.POKER, 'THE REUNION', 'Απόψε', seconds=16)
def reunion(viewer):
  """The big one, with the clock."""
  night = tonight(viewer)
  return night and about(
    night,
    _('Το βλέπεις γιατί σήμερα όλα είναι πόκερ.'),
    _('Απόψε, {hour}: το φως πάνω από το τραπέζι ανάβει', hour=night.hour),
  )


@spot('felt', clubs.POKER, 'THE TABLE', 'Το τραπέζι')
def felt(viewer):
  """The table that everybody knows. Who sits there is anybody in the world."""
  night = tonight(viewer)
  return night and about(
    night,
    _('Το βλέπεις γιατί το τραπέζι το ξέρουν όλοι. Ποιος κάθεται, κανείς.'),
    _('Δέκα θέσεις, κανένα όνομα'),
    people=random.sample(poker_cast.CAST, SEATS),
  )


@spot('coming', clubs.POKER, 'IT’S COMING', 'Κάτι έρχεται', seconds=13)
def coming(viewer):
  """The house of tonight, that everybody has heard of (Lipis, 2026-12-31: "it's coming")."""
  night = tonight(viewer)
  if not night or not night.house:
    return None
  return about(
    night,
    _('Το βλέπεις γιατί στο {place} άναψαν τα φώτα.', place=night.house.name),
    _('Κάτι έρχεται στο {place}. Κλείδωσε, ή φέρε μάρκες.', place=night.house.name),
    christmas=wears_lights(),
  )


@spot('hours', clubs.POKER, 'TONIGHT', 'Το πρόγραμμα της νύχτας')
def hours(viewer):
  night = tonight(viewer)
  return night and about(
    night,
    _('Το βλέπεις γιατί κάποιος πρέπει να ξέρει πότε αρχίζει. Πότε τελειώνει, κανείς.'),
    _('Απόψε, {hour}: πρώτη μοιρασιά', hour=night.hour),
  )


@spot('knock', clubs.POKER, 'WE WANT YOU', 'Ανοιχτό κάλεσμα', seconds=10)
def knock(viewer):
  night = tonight(viewer)
  return night and about(
    night,
    _('Το βλέπεις γιατί να χτυπήσει την πόρτα μπορεί ο καθένας.'),
    _('Καλεσμένοι όλοι. Να χτυπήσουν.'),
  )


###############################################################################
# Whoever might come
###############################################################################
@spot('contender', clubs.POKER, 'MIGHT SIT DOWN', 'Υποψήφιοι παίχτες', seconds=18)
def contender(viewer):
  """Three of them, one after the other, and what has been heard of each."""
  night = tonight(viewer)
  chosen = some_of_them(RUNNERS) if night else []
  return chosen and about(
    night,
    _('Το βλέπεις γιατί ίσως κάτσουν. Ίσως και όχι. Το τηλέφωνο δεν το σηκώνουν.'),
    _('Ίσως κάτσουν απόψε: {names}', names=' · '.join(one.persona.short for one in chosen)),
    url=persona_url(chosen[0].persona),
    people=list(zip(chosen, random.sample(poker_promo.RUMOURS, RUNNERS))),
  )


@spot('chipper', clubs.POKER, 'CHIPPER', 'Τι γράφουν στο Chipper', seconds=14)
def chipper(viewer):
  night = tonight(viewer)
  chosen = [one.persona for one in some_of_them(CHIRPS)] if night else []
  return chosen and about(
    night,
    _('Το βλέπεις γιατί απόψε γράφουν όλοι και δεν λέει τίποτα κανείς.'),
    '%s: “%s”' % (chosen[0].short, poker_promo.CHIRPS[chosen[0].key]),
    chirps=[(persona, handle(persona), poker_promo.CHIRPS[persona.key]) for persona in chosen],
  )


@spot('gratin', clubs.POKER, 'INSTAGRATIN', 'Από το Instagratin')
def gratin(viewer):
  night = tonight(viewer)
  chosen = [one.persona for one in some_of_them(2 * SELFIES)] if night else []
  if not chosen:
    return None
  arts = random.sample(sorted({art for art, _said in poker_promo.SELFIES}), SELFIES)
  posts = [random.choice([one for one in poker_promo.SELFIES if one[0] == art]) for art in arts]
  return about(
    night,
    _('Το βλέπεις γιατί απόψε κανείς τους δεν βγαίνει. Το γράφουν και με hashtag.'),
    '%s: “%s”' % (chosen[0].short, posts[0][1]),
    posts=[
      # Whoever liked it is one of them as well.
      (persona, handle(persona), handle(fan), *post, random.randint(12, 98))
      for persona, fan, post in zip(chosen, chosen[SELFIES:], posts)
    ],
  )


@spot('extra', clubs.POKER, 'EXTRA', 'Έκτακτη έκδοση', seconds=10)
def extra(viewer):
  night = tonight(viewer)
  paper = random.choice(poker_promo.PAPERS)
  return night and about(
    night,
    _('Το βλέπεις γιατί η εφημερίδα το έμαθε πριν από εμάς.'),
    '%s: %s' % (paper[0], paper[2]),
    paper=paper,
  )


def handle(persona):
  """What they call themselves where people post things, as later in the night
  (tv/night/press.html)."""
  return '@' + persona.last.lower().replace(' ', '').replace('’', '')


# All of them, for the programme: they are on between the shows as well as in one.
NAMES = (
  'reunion',
  'felt',
  'coming',
  'hours',
  'knock',
  'contender',
  'chipper',
  'gratin',
  'extra',
)


###############################################################################
# The film
###############################################################################
@show('reunion', 'Η επανένωση', 'TONIGHT', 'suit-spade-fill', is_film=True, is_closed=True)
def trailer(viewer):
  """The gang is back together. Or most of it. Or nobody: that is what the end is for."""
  night = tonight(viewer)
  if not night:
    return
  *cards, name = film(
    _('Η επανένωση'),
    _('Πέρασαν χρόνια. Άλλαξαν πόλεις, δουλειές, γυαλιά.'),
    _('Το τραπέζι έμεινε εκεί που ήταν.'),
    _('Και απόψε, κάποιος άναψε το φως.'),
    soon=_('Απόψε, {hour}. Όσοι έρθουν.', hour=night.hour),
    when=_('Απόψε'),
    url=flask.url_for('club_poker'),
    art='cards',
  )
  yield from cards
  yield from from_spot('coming', viewer)
  yield from from_spot('contender', viewer)
  yield from from_spot('hours', viewer)
  yield name
