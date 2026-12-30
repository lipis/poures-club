"""The colours of a court in the pictures of a live match (og_live.py, live_story.py): of its
surface, or of the real Slam that it looks like on Poures TV (seasons.py, LOOKS). They are
those of static/src/style/courts.css, for what is drawn with Pillow."""

import collections

from og_scenes import BLUE_7
from og_scenes import BLUE_9
from og_scenes import GRAY_6
from og_scenes import GRAY_7
from og_scenes import GRAY_8
from og_scenes import GRAY_9
from og_scenes import GREEN_7
from og_scenes import GREEN_8
from og_scenes import GREEN_9
from og_scenes import INDIGO_7
from og_scenes import INDIGO_9
from og_scenes import LIME_4
from og_scenes import LIME_7
from og_scenes import TEAL_9
from og_scenes import WHITE
from og_scenes import YELLOW_4
from og_scenes import mix

BLACK = (0, 0, 0)  # oc-black
BLUE_4 = (77, 171, 247)  # oc-blue-4
BLUE_6 = (34, 139, 230)  # oc-blue-6
BLUE_8 = (25, 113, 194)  # oc-blue-8
CYAN_3 = (102, 217, 232)  # oc-cyan-3
CYAN_6 = (21, 170, 191)  # oc-cyan-6
GRAPE_3 = (229, 153, 247)  # oc-grape-3
GRAPE_8 = (156, 54, 181)  # oc-grape-8
GRAPE_9 = (134, 46, 156)  # oc-grape-9
LIME_9 = (92, 148, 13)  # oc-lime-9
ORANGE_2 = (255, 216, 168)  # oc-orange-2
ORANGE_3 = (255, 192, 120)  # oc-orange-3
ORANGE_4 = (255, 169, 77)  # oc-orange-4
ORANGE_6 = (253, 126, 20)  # oc-orange-6
ORANGE_8 = (232, 89, 12)  # oc-orange-8
ORANGE_9 = (217, 72, 15)  # oc-orange-9
VIOLET_2 = (208, 191, 255)  # oc-violet-2
VIOLET_8 = (103, 65, 217)  # oc-violet-8

# Inside its lines, outside them and the darker stripes of grass; the walls and what runs on
# top of them; the empty seats behind it, those at its sides and what is under them; what is
# behind the scoreboard, the points on it and those that can win something; the way in; how
# dark its edges are; and whether og/courts/ has what is behind the stand.
Court = collections.namedtuple(
  'Court', 'inside outside stripes wall trim seats sides dark paper lit big door night view'
)


def _court(inside, outside, stripes=None, **rest):
  """A court with everything that it doesn't say worked out from the ground."""
  plain = {
    'wall': mix(outside, GRAY_9, 0.55),
    'trim': None,
    'seats': mix(outside, GRAY_9, 0.5),
    'sides': mix(outside, GRAY_9, 0.62),
    'dark': mix(outside, GRAY_9, 0.84),
    'paper': GRAY_9,
    'lit': LIME_4,
    'big': YELLOW_4,
    'door': inside,
    'night': 0.36,
    'view': False,
  }
  return Court(inside, outside, stripes, **{**plain, **rest})


COURTS = {
  'hard': _court(BLUE_7, BLUE_9),
  'clay': _court(ORANGE_8, ORANGE_9),
  'grass': _court(GREEN_8, GREEN_9, GREEN_7),
  'paris': _court(
    mix(ORANGE_8, GRAY_6, 0.16),
    mix(ORANGE_9, GRAY_6, 0.16),
    wall=mix(TEAL_9, GRAY_9, 0.42),
    trim=ORANGE_6,
    seats=mix(ORANGE_3, GRAY_6, 0.38),
    sides=mix(ORANGE_3, GRAY_7, 0.6),
    dark=mix(GRAY_7, ORANGE_2, 0.16),
    paper=mix(TEAL_9, GRAY_9, 0.66),
    lit=ORANGE_4,
    view=True,
  ),
  'london': _court(
    mix(GREEN_8, LIME_9, 0.24),
    mix(GREEN_8, LIME_9, 0.24),
    mix(GREEN_7, LIME_7, 0.26),
    wall=mix(GREEN_9, GRAY_9, 0.54),
    trim=VIOLET_8,
    seats=mix(GREEN_9, GRAY_7, 0.24),
    sides=mix(GREEN_9, GRAY_7, 0.4),
    dark=mix(GREEN_9, GRAY_8, 0.66),
    paper=mix(GREEN_9, GRAY_9, 0.66),
    lit=VIOLET_2,
    view=True,
  ),
  'new-york': _court(
    mix(BLUE_9, GRAY_6, 0.26),
    mix(LIME_9, GRAY_6, 0.52),
    wall=mix(INDIGO_9, GRAY_9, 0.56),
    trim=YELLOW_4,
    seats=mix(INDIGO_9, GRAY_9, 0.42),
    sides=mix(INDIGO_9, GRAY_9, 0.56),
    dark=mix(INDIGO_9, GRAY_9, 0.8),
    paper=mix(INDIGO_9, GRAY_9, 0.66),
    lit=YELLOW_4,
    big=ORANGE_4,
    view=True,
  ),
  'melbourne': _court(
    BLUE_8,
    mix(BLUE_4, CYAN_6, 0.28),
    wall=BLUE_9,
    trim=WHITE,
    seats=mix(BLUE_6, GRAY_7, 0.26),
    sides=mix(BLUE_6, GRAY_7, 0.45),
    dark=mix(BLUE_9, GRAY_8, 0.44),
    paper=mix(BLUE_9, GRAY_9, 0.58),
    lit=CYAN_3,
    view=True,
  ),
  'finals': _court(
    mix(INDIGO_7, BLUE_7, 0.5),
    mix(INDIGO_9, BLACK, 0.42),
    wall=mix(GRAPE_9, BLACK, 0.4),
    trim=GRAPE_3,
    seats=mix(GRAPE_9, BLACK, 0.66),
    sides=mix(GRAPE_9, BLACK, 0.72),
    dark=mix(GRAPE_9, BLACK, 0.87),
    paper=mix(GRAPE_9, GRAY_9, 0.64),
    door=GRAPE_8,
    night=0.52,
    view=True,
  ),
}
