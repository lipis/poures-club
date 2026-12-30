"""The paparazzi of Poures TV: the dinner of a bet, on a channel that everybody sees (Lipis,
2026-12-30: "give the option for the finalists, for the people, to choose if they want to have
paparazzis or not, which means that we're gonna be in public TV").

It is a spot like all the others (tv_spots.py, templates/tv/spot/dinner_news.html), but the only
one that says more than the site does: where somebody is, and with whom. So it says what they
told it to, and nothing else (bets.comment):

1. With a yes of both of the two, from the day before until a day after the start: which day,
   never the hour, where, what is on the table and who is said to come. A guest has a name only
   with a yes of their own, and the rest of them are people in dark glasses, nobody knows how
   many. The picture of the dinner comes with it, if nobody at the table said no.
2. With a no of one of them, from the start until a day after it: a blurry photo and "no
   comment". It is a drawing, the same one for every dinner, and neither its words nor its link
   say who it was or where.
3. Until both have answered, nothing.

It is the same for whoever watches, without an account too, and goes on before all the others.
They can change their mind at any moment, so nobody keeps what it says."""

import random

import flask

import bet_places
import bets
import clubs
from i18n import gettext as _
import model
import slam_store

from . import tv_spots
from .bet import bet_url
from .bet import dinner_url

EVENING = 18  # from this hour on, today is tonight
FIRST = (bets.NOW, bets.SOON, bets.PAST)  # which one goes on, when there are more than one


def day_of(at, stage):
  """Which day it is, for a public that has no business with the hour."""
  if stage == bets.NOW:
    return _('Τώρα')
  local = slam_store.to_local(at)
  days = (local.date() - slam_store.today()).days
  if days:
    return _('Αύριο') if days > 0 else _('Χθες')
  return _('Απόψε') if local.hour >= EVENING else _('Σήμερα')


def in_the_news():
  """(a bet, what its dinner is for the TV) of the one to show, or None. A no has something to
  show only once there is somebody to take a photo of."""
  found = []
  for dinner_db in model.BetDinner.query().fetch():
    stage = bets.news_of(dinner_db)
    shown = bets.by_ref(dinner_db.key.id()) if stage else None
    comment = bets.comment(shown) if shown and shown.stage == 'over' else None
    if comment or (comment is False and stage != bets.SOON):
      found.append((not comment, FIRST.index(stage), shown))
  found.sort(key=lambda one: one[:2])
  return (found[0][2], FIRST[found[0][1]]) if found else None


def no_comment():
  """It isn't in the line at the bottom of the screen: the top of the ranking runs there too,
  and next to these words it would look as if it said who."""
  why = _('Το βλέπεις γιατί κάποιοι δεν ήθελαν να το δεις.')
  return dict(near=tv_spots.LIVE, url='', why=why, news='')


def report(shown, stage):
  """What the TV says of a dinner with a yes of both."""
  guest_dbs, has_others = bets.guest_list(shown)
  shows_picture = stage == bets.PAST and bets.is_picture_on_tv(shown)
  # Whoever took the whole bill in the end is known at the table, and nowhere else.
  is_as_said = not bets.treat_of(shown)
  show = story(shown.players, shown.place, stage, day_of(shown.at, stage), guest_dbs, has_others)
  return dict(
    show,
    host=bets.winner(shown) if is_as_said else None,
    picture=dinner_url(shown) if shows_picture else None,
    # The dinner of a bet is open to every member, whatever they play (bet.bet_view).
    url=bet_url(shown),
    why=_('Το βλέπεις γιατί είπαν ναι στους παπαράτσι.'),
  )


def story(two, place_key, stage, day, guest_dbs, has_others):
  """All that the screen needs, and the same in one line for whoever can't see it."""
  names = {'name1': two[0].nickname, 'name2': two[1].nickname}
  food = tv_spots.food_of_place(place_key)
  line = '%s: %s, %s' % (day, _('Δείπνο με {name1} και {name2}', **names), _(food['place'].name))
  if stage == bets.SOON:
    said = _('Λένε ότι έρχονται και:')
  else:
    said = _('Στο τραπέζι είδαμε και:')
  if guest_dbs:
    line += '. %s %s' % (said, ', '.join(guest_db.nickname for guest_db in guest_dbs))
  show = {'two': two, 'stage': stage, 'day': day, 'said': said}
  show.update(guests=guest_dbs, has_others=has_others)
  return dict(show, near=tv_spots.LIVE, news=line, **food)


def example():
  """For whoever runs Tennis, in a match that plays itself: one of the two that there are."""
  top = tv_spots.ranked()
  if len(top) < 2 or random.random() < 0.5:
    show = no_comment()
  else:
    place_key = next(iter(bet_places.PLACES))
    show = story(top[:2], place_key, bets.NOW, _('Τώρα'), top[2:4], True)
    show.update(host=top[0], picture=None, url=flask.url_for('bets_page'))
  return dict(show, why=tv_spots.for_whom(_('όταν ένα δείπνο έχει παπαράτσι')))


@tv_spots.spot('dinner_news', clubs.TENNIS, 'PAPARAZZI', 'Παπαράτσι', seconds=14)
def paparazzi(viewer):
  found = in_the_news()
  if not found:
    return example() if viewer.all else None
  shown, stage = found
  return report(shown, stage) if bets.comment(shown) else no_comment()
