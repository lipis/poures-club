"""What the bench of the Academy (control/academy.py) has for whoever it belongs to, about
themselves: a better way to look after a profile than its page with all the fields (Lipis,
2026-12-30: "simple options", and none of them in a hurry).

1. One small thing a day, a photo or a line for their own page (control/road_own.py). Before
   those comes a photo of them for their profile, if the one there is only what their account
   came with. "Later" puts it off for weeks and all they hear is not to worry. On a day with
   nothing to ask, or until they have read the rules of the room (branches.py), there is no
   card at all, and nothing says how much is left.
2. Until they give something, its place has what we have: a potato that does what they did that
   day, or the line that came with the page. What they give takes that place at once, and stays
   there until the day is over with the way to where it went.
3. How the others see them: the top of their page (control/athletes.py) and the page of their
   own, with a new photo one tap away."""

from datetime import UTC
from datetime import datetime

import flask

import branches
import my_runs
import road
import road_own
import secret_pages
import slam_store

from i18n import gettext as _

from .athletes import card_of
from .road_own import given_today
from .road_own import is_put_off
from .road_own import question
from .secret_page import TapForm
from .secret_page import is_open

FACE = 'face'  # the key of the question for a photo of them


def scene_of(one):
  """What the potato does until there is a photo (macro/academy_crew.html)."""
  if one['key'] == road_own.SHOP:
    return 'shop'
  if one['on_wheels']:
    return 'riding'
  return 'mountain' if one['row']['up'] >= road.STEEP else 'running'


def about_face(me):
  """The question for a photo of them, unless they have picked one already."""
  if me.photo:
    return []
  text = _('Έχεις καμιά πιο αθλητική φωτογραφία;')
  return [{'key': FACE, 'kind': 'face', 'title': _('Το προφίλ σου'), 'text': text}]


def given(me, profile):
  """What they gave today: {kind, url: where they see it}, with the text of a line, or the id of a
  photo and its day. profile: where the others see their face."""
  found = given_today(me)
  if found:
    one, url = found
    if 'text' in one:
      return {'kind': 'words', 'url': url, 'text': one['text']}
    day = my_runs.day_of(one) if one['at'] else None
    return {'kind': 'photo', 'url': url, 'photo': one['id'], 'day': day}
  # The number of a photo is when it came, in milliseconds.
  day = slam_store.local_date(datetime.fromtimestamp(me.photo / 1000, UTC)) if me.photo else None
  return {'kind': 'face', 'url': profile} if day == slam_store.today() else None


def asked(me):
  """What they are asked today, or None."""
  one = question(me, about_face(me))
  return one and dict(one, scene=scene_of(one) if one['kind'] == 'photo' else None)


def page_of(me):
  """What the template needs, for whoever the bench belongs to."""
  athlete = card_of(me)
  profile = athlete['url'] if athlete else flask.url_for('player_profile', username=me.username)
  done = given(me, profile)
  waits = done or not branches.BRANCHES['academy'].read_on(me)
  return {
    'given': done,
    'asked': None if waits else asked(me),
    'later': not done and is_put_off(me),
    'athlete': athlete,
    'profile': profile,
    # As their profile has them (bit/own_pages.html).
    'pages': [('road_page', is_open('road'), False)] if secret_pages.is_about('road', me) else [],
    'tap': TapForm(),
  }
