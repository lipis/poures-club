"""The crazy ones (crazy.py) on Poures TV: a show with many of them, for when nobody plays, and an
ad with one at a time. Somebody's face in black and white, as big as the screen, a number in
lights and one dry line about it (templates/tv/spot/crazy.html, tv-crazy.css).

Whoever has run a marathon under three hours comes first. The clock runs the last seconds of
their race, and at the finish line they get their colours back (site/tv.ts).

What they did is on the site for everybody already. Nobody is laughed at for having lost: of a
match that surprised us only the one who won has a name here."""

import collections
import random

import flask

import chess_club
import clubs
import config
import crazy
import former
import garmin_club
import rating
from i18n import format_date
from i18n import format_number
from i18n import gettext as _
import match_cache

from .athletes import athlete_url
from .history import founder_members
from .history import garmin_members
from .records import kept_records
from .tv_shows import dice_of
from .tv_shows import has_a_page
from .tv_shows import name_of
from .tv_shows import players_of_chess
from .tv_shows import scene
from .tv_shows import Scene
from .tv_shows import show
from .tv_spots import match_url
from .tv_spots import spot
from .watch import linked
from .watch import rankings

STRIPS = 8  # faces side by side

# number: a whole one, or the time of a race. unit: what it counts. text: the line about it. url:
# where all of it is.
Said = collections.namedtuple('Said', 'number unit text url')


###############################################################################
# What they did
###############################################################################
def everything():
  """(the feats of whoever has a page, {the key of each: the member})."""
  feats = found_in_the_watches() + crazy.in_records(kept_records()['groups'])
  players = {handle: user_db.key for handle, user_db in players_of_chess().items()}
  feats += crazy.in_chess(chess_club.finished(), players)
  keys = list(dict.fromkeys(key for feat in feats for key in feat.who))
  people = {db.key: db for db in former.members(keys) if has_a_page(db)}
  return [feat for feat in feats if all(key in people for key in feat.who)], people


def found_in_the_watches():
  runners, riders = garmin_members(clubs.MARATHON), garmin_members(clubs.CYCLING)
  runs, rides = rankings(clubs.MARATHON, runners), rankings(clubs.CYCLING, riders)
  hills = rankings(clubs.TRAILS, garmin_members(clubs.TRAILS))
  both = {db.key: db for db in runners + riders}
  farthest = lambda boards, key='farthest': next(one for one in boards if one['key'] == key)
  return [
    *crazy.sub_3s(runs),
    *crazy.in_ranking(crazy.RUN, farthest(runs)),
    *crazy.in_ranking(crazy.RIDE, farthest(rides)),
    *crazy.in_ranking(crazy.CLIMB, farthest(rides, 'climb')),
    *crazy.in_ranking(crazy.TOP, farthest(hills, 'top')),
    *crazy.in_ranking(crazy.EARTH, garmin_club.total_board(*linked(list(both.values())))),
  ]


###############################################################################
# What we say about it
###############################################################################
def said(feat, dbs):
  kind, value, theirs = feat.kind, feat.value, athlete_url(dbs[0])
  number, km = round(value), round(value / 1000)
  if kind == crazy.SUB_3:
    pace = garmin_club.format_time(value / garmin_club.LENGTHS[6] * 1000)
    unit = _('Ιδρυτής και sub-3') if dbs[0].founder else 'Sub-3'
    unit = unit.replace('-', '\u2011')  # no line ends after this hyphen
    text = _('{pace} το χιλιόμετρο. Και μετά άλλα 41 ίδια.', pace=pace)
    return Said(garmin_club.format_time(value), unit, text, theirs + '#sub-3')
  if kind == crazy.RUN:
    text = _('Ο μαραθώνιος τελείωσε στα 42. Κανείς δεν πρόλαβε να το πει.')
    if value >= crazy.TWO_MARATHONS:
      text = _('Δύο μαραθώνιοι, ο ένας μετά τον άλλον. Ο πρώτος ήταν για ζέσταμα.')
    return Said(km, _('χλμ. με τα πόδια'), text, theirs)
  if kind == crazy.RIDE:
    text = _('Στο σπίτι είπε: «πάω μια βόλτα». Το φαγητό κρύωσε δύο φορές.')
    return Said(km, _('χλμ. με το ποδήλατο'), text, theirs)
  if kind == crazy.CLIMB:
    text = _('Ένας Όλυμπος και κάτι, με το ποδήλατο. Οι θεοί άκουσαν κουδουνάκι.')
    return Said(number, _('μέτρα ανηφόρα', n=number), text, theirs)
  if kind == crazy.TOP:
    text = _('Στο σπίτι των θεών. Δεν ήταν κανείς μέσα.')
    if value > crazy.OLYMPUS:
      text = _('Πιο ψηλά από τους θεούς. Παραπονέθηκαν για τη φασαρία.')
    return Said(number, _('μέτρα πάνω από τη θάλασσα', n=number), text, theirs)
  if kind == crazy.EARTH:
    laps = format_number(value / garmin_club.EARTH, 1)
    text = _('{n} φορές ο γύρος της Γης. Ακόμα ψάχνει πού πάρκαρε.', n=laps)
    return Said(number, _('χλμ. συνολικά'), text, theirs)
  if kind == crazy.STREAK:
    text = _('Οι αντίπαλοι λένε ότι ήταν προπόνηση.')
    return Said(
      number, _('νίκες στη σειρά', n=number), text, flask.url_for('records') + '#win_streak'
    )
  if kind == crazy.UPSET:
    text = _('{n} Elo πιο κάτω, και κέρδισε. Η ρακέτα δεν ξέρει μαθηματικά.', n=number)
    url = match_url(match_cache.matches()[feat.more])
    chance = round(100 * rating.probability(value, 0))
    return Said(chance, _('τοις εκατό να κερδίσει', n=chance), text, url)
  if kind == crazy.COURT:
    text = _('Το γήπεδο έχει ακόμα το χρώμα του. Τα παπούτσια όχι.')
    return Said(
      number, _('μέρες στο γήπεδο', n=number), text, flask.url_for('records') + '#days_played'
    )
  text = _('Στο τέλος κάποιος βαρέθηκε πρώτος.')
  if feat.more:
    text = _('Και στο τέλος, ισοπαλία.')
  return Said(number, _('μέρες για μία παρτίδα', n=number), text, flask.url_for('club_chess'))


def shown(feat, people, is_alone):
  """(what the template asks for, where a tap leads, all of it in one line)."""
  dbs = [people[key] for key in feat.who]
  one, names = said(feat, dbs), '\xa0– '.join(map(name_of, dbs))
  is_race = feat.kind == crazy.SUB_3
  day = feat.day and format_date(feat.day)
  if is_race:
    line = '%s: %s, %s' % (names, one.unit, one.number)
  else:
    line = '%s: %s %s' % (names, format_number(one.number), one.unit)
  what = {
    'dbs': dbs,
    'names': names,
    # There are no dots in lights, only a small gap for the thousands.
    'number': one.number if is_race else f'{one.number:,}'.replace(',', ' '),
    'unit': one.unit,
    'text': one.text,
    'when': [part for part in (is_race and feat.more, day) if part],
    # The seconds of a race, for its clock, and what somebody has written on the road.
    'finish': feat.value if is_race else None,
    'is_alone': is_race and is_alone,
  }
  return what, one.url, line


def is_only_one(feats):
  return sum(feat.kind == crazy.SUB_3 for feat in feats) == 1


###############################################################################
# On the air
###############################################################################
@show('crazy', 'Οι τρελοί μας', 'MASH DIFFERENT', 'emoji-dizzy-fill')
def crazy_ones(viewer):
  """The marathon under three hours, and then the rest of them, not the same ones every day."""
  feats, people = everything()
  if not feats:
    return
  chosen = crazy.chosen(feats, dice_of(viewer, 'crazy'))
  faces = [people[key] for key in dict.fromkeys(key for feat in chosen for key in feat.who)]
  yield crew(
    faces[:STRIPS],
    _('Στην υγειά των τρελών.'),
    _('Είπαν «πάω μια βόλτα» και γύρισαν την άλλη μέρα.'),
    seconds=7,
  )
  for feat in chosen:
    what, url, line = shown(feat, people, is_only_one(feats))
    seconds = 16 if feat.kind == crazy.SUB_3 else 10
    yield Scene('spot', seconds, url, line, dict(what, spot='crazy'))
  founder_dbs = [db for db in founder_members() if has_a_page(db)]
  if founder_dbs:
    years = viewer.today.year - config.FOUNDED_YEAR
    yield crew(
      founder_dbs[:STRIPS],
      'Mash different.',
      _('Μπήκαν για μία ώρα. Πάνε {n} χρόνια.', n=years),
      url=flask.url_for('history') + '#founders',
      has_names=True,
    )


def crew(dbs, head, text, seconds=9, url='', has_names=False):
  """Some of us side by side."""
  line = '%s %s' % (head, text)
  return scene('crew', seconds, url, line, dbs=dbs, head=head, text=text, has_names=has_names)


@spot('crazy', None, 'MASH DIFFERENT', 'Οι τρελοί μας', seconds=14)
def crazy_one(viewer):
  """What they did themselves, or else anybody. A marathon under three hours is on as often as
  all the rest together."""
  feats, people = everything()
  if not feats:
    return None
  mine = [feat for feat in feats if any(map(viewer.is_me, map(people.get, feat.who)))]
  found = mine or feats
  first = [feat for feat in found if feat.kind == crazy.SUB_3]
  feat = random.choice(random.choice([first, found]) or found)
  what, url, line = shown(feat, people, is_only_one(feats))
  why = _('Το βλέπεις γιατί κάθεσαι. Εκείνοι δεν ξέρουν πώς γίνεται.')
  if mine:
    why = _('Το βλέπεις γιατί το έκανες εσύ. Κανείς δεν ξέρει γιατί.')
  return dict(what, near=viewer.near(*what['dbs']), url=url, why=why, news=line)
