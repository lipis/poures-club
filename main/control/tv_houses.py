"""The places of the Poker club, as ads of Poures TV (Lipis, 2026-12-31: "in general advertise
poker with their houses", "if they are open flashy", "if they are not done yet.. lost and
abandoned", "from ny"). Every day, and not only before a night.

1. A place that its owner has set up (poker_house.py) is open. Its name is on the roof in neon,
   the lights of the street are on, and somebody has written what they thought of it.
2. One that isn't set up yet is lost and abandoned: boards, a rat, and a name with one letter that
   still tries. Whoever it belongs to gets their own before anybody else's, and there a tap opens
   the form that turns the lights on. So it is for whoever runs the club, with any of them.
3. All of us see them, and a visitor none. What they say of a place is the name that all of us have
   for it, its part of the New York of the club (poker_turf.py) and its drawing
   (macro/poker_home.html). Nothing says where it really is, whose face goes with it, or that there
   are kids.

What has been written about them is in poker_promo.py."""

import random

import flask

import card_backs
import clubs
from i18n import gettext as _
import poker_house
import poker_promo
import poker_store

from .poker import wears_lights
from .tv_reunion import house_of
from .tv_spots import spot

# The two colours that the sign of a place is lit in, a luck of its own like its build.
NEONS = (
  ('pink', 'cyan'),
  ('cyan', 'pink'),
  ('yellow', 'red'),
  ('lime', 'grape'),
  ('orange', 'cyan'),
  ('violet', 'yellow'),
)


def seen(house):
  """A place as anybody may see it, and what they have to know to draw it."""
  neon, second = NEONS[card_backs.seed(house.user.key.id()) // 13 % len(NEONS)]
  return dict(house=house._replace(kids=False, photo=''), neon=neon, second=second)


def lost():
  """Whose places nobody has opened yet. The one that the special night is at isn't in it until
  that is over: whatever its owner has tapped, there is a light on in there."""
  night_db = poker_store.special_night()
  house = house_of(night_db) if night_db and night_db.status != 'closed' else None
  return [
    user_db for user_db in poker_house.missing() if not house or user_db.key != house.user.key
  ]


def letters(name):
  """Of a sign that nobody looks after: which letter still tries, and which one hangs from a wire.
  Never the first one, or nobody could read it."""
  return random.sample([n for n, letter in enumerate(name) if n and letter != ' '], 2)


@spot('yavka', clubs.POKER, 'OPEN ALL NIGHT', 'Ανοιχτή γιάφκα', seconds=14)
def yavka(viewer):
  """One of those that are open."""
  houses = poker_house.everyone() if viewer.in_crew else []
  if not houses:
    return None
  house = random.choice(houses)
  words, who = random.choice(poker_promo.REVIEWS)
  return dict(
    seen(house),
    near=viewer.near(house.user, club=clubs.POKER),
    url=flask.url_for('club_poker', _anchor='houses'),
    why=_('Το βλέπεις γιατί η γιάφκα είναι δική σου. Και ο λογαριασμός του ρεύματος.')
    if viewer.is_me(house.user)
    else _('Το βλέπεις γιατί στο {place} τα φώτα δεν σβήνουν ποτέ.', place=house.name),
    news=_('Ανοιχτό όλη τη νύχτα: {place}', place=house.name),
    words=words,
    who=who,
    christmas=wears_lights(),
  )


@spot('ruin', clubs.POKER, 'LOST AND ABANDONED', 'Εγκαταλειμμένη γιάφκα', seconds=14)
def ruin(viewer):
  """One that nobody has opened yet, their own first."""
  user_dbs = lost() if viewer.in_crew else []
  if not user_dbs:
    return None
  mine = next((user_db for user_db in user_dbs if viewer.is_me(user_db)), None)
  house = poker_house.of(mine or random.choice(user_dbs))
  # The form is for its owner, and for whoever runs the club (control/poker_house.py).
  opens = bool(mine) or poker_store.runs_club(viewer.member_db)
  if mine:
    why = _('Το βλέπεις γιατί η γιάφκα είναι δική σου. Πάτα, και ανάβουν τα φώτα.')
  elif opens:
    why = _('Το βλέπεις γιατί έχεις τα κλειδιά για όλες τις γιάφκες. Πάτα, και ανάβουν τα φώτα.')
  else:
    why = _('Το βλέπεις γιατί κάποιος ξέχασε ότι έχει γιάφκα.')
  return dict(
    seen(house),
    near=viewer.near(house.user, club=clubs.POKER),
    url=flask.url_for('poker_house_rules', user_id=None if mine else house.user.key.id())
    if opens
    else flask.url_for('club_poker', _anchor='houses'),
    why=why,
    news=_('Χαμένο και εγκαταλειμμένο: {place}', place=house.name),
    words=random.choice(poker_promo.RUINS),
    mine=bool(mine),
    opens=opens,
    letters=letters(house.name),
  )
