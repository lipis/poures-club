"""The real news on Poures TV (real_life.py): a Grand Slam that is on now, or who has just won one.

The channel is ours, so this is an aside in it, and nothing that matters. It comes on as one of the
ads (tv_spots.py), so whoever runs the channel can turn it off, and a browser has it once an hour at
most (site/tv-real.ts). Along the bottom it is the last line. No show has it, not even the news at
eight.

Wherever it is, the mark is on it: REAL LIFE, the same for everybody, in the same blue, with its
tick, and across the whole picture as on a photo that is somebody else's. Nothing else on the
channel may wear it. The words next to it say it in the language of whoever watches, and a tap
opens the page that it is from."""

import clubs
from i18n import get_lang
from i18n import gettext as _
from i18n import plural
import real_life
import tv_desk

from .tv_spots import REST
from .tv_spots import spot

NAME = 'real'
MARK = 'REAL LIFE'
ICONS = {key: icon for key, icon, _name in clubs.CLUBS}


def in_words(what):
  return what[get_lang()] if isinstance(what, dict) else what


def width_of(big):
  """About how many figures wide it is, for the size that it is written in (tv-real.css)."""
  return round(sum(0.45 if letter in ':.,/ ' else 1 for letter in big.replace('\u2002', ' ')), 2)


def about(one, today):
  if one.big is None:  # it is being played
    left = (one.until - today).days + 1  # with today
    big, unit, day = str(left), plural(left, 'μέρα έμεινε', 'μέρες έμειναν'), today
    says = _('Γίνεται στ’ αλήθεια')
    why = _('Το βλέπεις γιατί γίνεται στ’ αλήθεια. Το διαβάσαμε στο {site}.', site=one.site)
  else:
    big, unit, day = in_words(one.big), in_words(one.unit), one.day
    says = _('Έγινε στ’ αλήθεια')
    why = _('Το βλέπεις γιατί έγινε στ’ αλήθεια. Το διαβάσαμε στο {site}.', site=one.site)
  return dict(
    near=REST,
    url=one.url,
    why=why,
    news='%s: %s' % (MARK, in_words(one.head)),
    mark=MARK,
    says=says,
    icon=ICONS[one.club],
    big=big,
    wide=width_of(big),
    unit=unit,
    day=day,
    place=in_words(one.place),
    head=in_words(one.head),
    line=in_words(one.line),
    site=one.site,
  )


@spot(NAME, None, MARK, 'Στην πραγματική ζωή')
def real(viewer):
  one = real_life.on_air(viewer.today)
  return about(one, viewer.today) if one else None


def along_the_bottom(viewer):
  """What is after everything of ours along the bottom: [(the mark, the line)]."""
  one = real_life.on_air(viewer.today) if tv_desk.is_on(tv_desk.SPOT, NAME) else None
  return [(MARK, in_words(one.head))] if one else []
