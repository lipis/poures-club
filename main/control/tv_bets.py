"""The big bets on Poures TV, the ones for a dinner (bets.py), and the ads of the company that
has them, Stoixismash (Lipis, 2026-12-31: "add the big bets on TV", "how many days is not
finished", "put some pressure and of course the betting company special ads").

1. A big bet is a fight night: the two, the score, the chances of each, the dinner, and for how
   many days nobody has finished it, the same number as on its page. One of them is an ad at a
   time, and all of them together are a show, with the first bet of all before the others.
2. The more days, the more pressure. It is for the two together, and once the bet is over only
   for whoever owes the dinner. With a day for the dinner there is none.
3. What the two said to the paparazzi goes for this too (dinner_news.py): after a no nobody
   hears of their dinner, and with a yes the paparazzi have it.
4. The company makes fun of itself. It is ours, with no word or look of a real one, it says no
   amount, and what it promises is true: these are the rules of the bets.

All of it is for whoever sees the bets on the site (viewer.sees_bets)."""

import random

import flask

import bets
import clubs
from i18n import gettext as _

from . import tv_spots
from .bet import bet_url
from .tv_shows import as_scene
from .tv_shows import dice_of
from .tv_shows import show

# Days without an end, and what the TV says from then on. The place in the list is how loud.
PLAY = (
  (0, 'Φρέσκο είναι ακόμα. Για πόσο;'),
  (8, 'Παίξτε! Το τραπέζι κρυώνει.'),
  (31, 'Ο σεφ ρωτάει αν ζείτε.'),
  (91, 'Ο σερβιτόρος βγήκε στη σύνταξη. Εσείς;'),
)
PAY = (
  (0, 'Το τραπέζι περιμένει.'),
  (2, '{name}, κράτα τραπέζι!'),
  (bets.LATE_DAYS + 1, 'Άντε, κάντε το πια!'),
  (31, '{name}, πεινάει όλο το club.'),
)
LAST_MATCH = 'Ένας αγώνας και τελειώνει. Τι περιμένετε;'

# The ads of the company: what is on top, the big words, and the small ones under them.
SLOGANS = (
  ('Μπόνους για όποιον χάσει', 'Χάνεις; Τρως.', 'Ο μόνος χαμένος που φεύγει χορτάτος.'),
  ('Cash out', 'Δεν έχει.', 'Παίζεις μέχρι να τελειώσει, ή μέχρι να κρεμάσεις τη ρακέτα.'),
  ('Μεγάλα κέρδη', 'Κέρδισες; Πληρώνεις!', 'Διάβασε τους όρους. Είναι μία γραμμή, αυτή εδώ.'),
  ('Σίγουρο στοίχημα', 'Πόνταρε πάνω σου.', 'Κανείς δεν ξέρει καλύτερα πόσο άσχημα παίζεις.'),
  ('Χωρίς προθεσμία', 'Βιάσου αργά.', 'Εμείς περιμένουμε. Το ψάρι δεν ξέρουμε.'),
)


def pressure(shown):
  """(how loud, from 0 to 3, and the words) for the two of a bet that isn't finished."""
  if shown.stage == 'over':
    if bets.phase(shown) != bets.PLAN:
      return 0, _(PAY[0][1])
    steps, days = PAY, bets.owed_days(shown)
  else:
    steps, days = PLAY, shown.days
  loud = max(n for n, (least, _words) in enumerate(steps) if days >= least)
  if shown.now['one_match']:
    return max(loud, 1), _(LAST_MATCH)
  host_db = bets.owes(shown)
  text = steps[loud][1]
  return loud, _(text, name=host_db.nickname) if '{name}' in text else _(text)


def unfinished(viewer):
  """The big bets that the TV may talk about: the first of all, then the dinners that are owed,
  the oldest before the others, and then what is still played, the last one first."""
  if not viewer.sees_bets:
    return []
  found = [shown for shown in bets.everything() if bets.is_unfinished(shown) and is_told(shown)]
  day = lambda shown: (shown.now['day'] if shown.stage == 'over' else shown.started).toordinal()
  over = sorted((one for one in found if one.stage == 'over'), key=day)
  on = sorted((one for one in found if one.stage == 'on'), key=day, reverse=True)
  return sorted([*over, *on], key=lambda shown: not bets.is_first(shown))


def is_told(shown):
  if shown.stage != 'over':
    return True
  if bets.phase(shown) == bets.PAID or bets.comment(shown) is False:
    return False  # they have had it, or it is nobody's business
  return not (bets.is_on_tv(shown) and bets.news_of(shown.table))


def about(viewer, shown):
  """All that the ad of a big bet needs."""
  owed = shown.stage == 'over'
  mine = any(viewer.is_me(player_db) for player_db in shown.players)
  days = bets.owed_days(shown) if owed else shown.days
  if owed:
    why = _('Το βλέπεις γιατί τα χρέη τιμής λέγονται στην τηλεόραση.')
    line = _('Χρωστάει δείπνο: {name}', name=bets.owes(shown).nickname)
  else:
    why = (
      _('Το βλέπεις γιατί τον λογαριασμό μπορεί να τον πληρώσεις εσύ.')
      if mine
      else _('Το βλέπεις γιατί κάποιος θα φάει τζάμπα, και δεν είσαι εσύ.')
    )
    names = ' – '.join(player_db.nickname for player_db in shown.players)
    line = '%s. %s' % (_('Ποιος κερνάει; {names}', names=names), _('Μέρα {n}', n=days))
  loud, words = pressure(shown)
  return dict(
    near=tv_spots.ME if mine else viewer.near(*shown.players),
    url=bet_url(shown),
    why=why,
    news=line,
    owed=owed,
    is_first=bets.is_first(shown),
    two=shown.players,
    host=bets.owes(shown),
    now=shown.now,
    percents=None if owed else bets.percents(shown),
    days=days,
    loud=loud,
    words=words,
    **tv_spots.food_show(shown),
  )


@tv_spots.spot('bet', clubs.TENNIS, 'BIG BET', 'Μεγάλο στοίχημα', seconds=14)
def big_bet(viewer):
  """One of the big bets that nobody has finished, another one every time. Whoever is in one
  that is owed has an ad of their own for it (tv_spots.debt)."""
  found = [
    shown
    for shown in unfinished(viewer)
    if shown.stage != 'over' or not any(map(viewer.is_me, shown.players))
  ]
  return about(viewer, random.choice(found)) if found else None


@tv_spots.spot('company', clubs.TENNIS, 'STOIXISMASH', 'Στοιχηματική', seconds=9)
def company(viewer):
  """The betting company of the house, with one of its slogans."""
  return slogan(random.choice(SLOGANS)) if viewer.sees_bets else None


def slogan(one):
  top, head, small = map(_, one)
  return dict(
    near=tv_spots.REST,
    url=flask.url_for('stoixismash', dinner=1),
    why=_('Το βλέπεις γιατί κάθε κανάλι έχει μια στοιχηματική. Αυτή είναι η δική μας.'),
    news='',
    top=top,
    head=head,
    small=small,
  )


@show('big-bets', 'Τα μεγάλα στοιχήματα', 'BETS', 'fire')
def big_bets(viewer):
  """All of them, one after the other, and a word from the company."""
  found = unfinished(viewer)
  kinds = {kind.name: kind for kind in tv_spots.KINDS}
  for shown in found:
    yield as_scene(tv_spots.ready(kinds['bet'], about(viewer, shown)))
  if found:
    line = dice_of(viewer, 'big-bets').choice(SLOGANS)
    yield as_scene(tv_spots.ready(kinds['company'], slogan(line)))
