"""The easter eggs that depend on data: the bagel and the white rabbit. The
rest (the potato and its words) is all in script/site/eggs.ts. Nothing on the
site mentions any of them (Lipis, 2026-12-23). What each member has found is
kept on their account and shows only in Admin > Members."""

from datetime import date
from datetime import datetime
import collections
import re

from google.appengine.ext import ndb

import clubs
import meetings

# For now only the admins get the eggs (Lipis, 2026-12-23: "now enable for
# admins only"). False opens them to everyone, visitors too. The photos in the
# tour are not behind it: they open the hidden pages for all.
ADMINS_ONLY = True
OPEN_TO_ALL = ('tour',)

# Every egg by the name script/site/eggs.ts reports it with: what the admin
# reads, how it's found (for the page of those who found them all), and where it
# lives. A new word needs its line here too.
Egg = collections.namedtuple('Egg', 'name how url')
EGGS = {
  'potato': Egg('The potato', 'Εφτά γρήγορα πατήματα στο λογότυπο.', '/'),
  'tour': Egg('A photo in the tour', 'Μια φωτογραφία στην ξενάγηση ανοίγει κάτι.', '/tour/'),
  'vamos': Egg('vamos', 'Χώμα παντού, και ο Rafa.', '/rafa/'),
  'maestro': Egg('maestro', 'Γρασίδι, και ο Roger.', '/roger/'),
  'ajde': Egg('ajde', 'Σκληρό γήπεδο, και ο Nole.', '/nole/'),
  '2008': Egg('2008', 'Εκείνος ο τελικός στο Wimbledon.', '/fedal/'),
  'goat': Egg('goat', 'Και οι τρεις μαζί. Η κουβέντα δεν έκλεισε.', '/big3/'),
  'jeans': Egg('jeans', 'Το τζιν που έγινε θέμα, και ο Magnus.', '/magnus/'),
  'deepblue': Egg('deepblue', 'Το μηχάνημα του 1997, και ο Kasparov.', '/kasparov/'),
  'greedisgood': Egg('greedisgood', 'Βρέχει χρυσάφι, χωρίς εργάτες.', '/clubs/warcraft3/'),
  'whosyourdaddy': Egg('whosyourdaddy', 'Οι ιδρυτές σε god mode.', '/clubs/warcraft3/'),
  'teapot': Egg(
    'The teapot', 'Το 418: τρία πατήματα στην τσαγιέρα γεμίζουν το ποτήρι.', '/teapot/'
  ),
  'bagel': Egg('The bagel', 'Δίπλα στο μηδέν, σε ένα 3-0.', '/'),
  'rabbit': Egg('The white rabbit', 'Τετάρτη βράδυ, μετά τις 22:00.', '/clubs/agents/'),
}

# The site keeps sets, not games: so many sets to nothing is bagel enough,
# and so is a comment that brags about a 6-0.
BAGEL_SETS = 3
BAGEL_COMMENT = re.compile(r'(?<![\d-])(6\s*[-–]\s*0|0\s*[-–]\s*6)(?![\d-])|bagel|κουλούρ', re.I)

# What the shaman says to a member who catches the rabbit: one a week.
SHAMAN_SAYS = (
  'Το κουτάλι δεν υπάρχει. Το deadline υπάρχει.',
  'Ο agent που συμφωνεί πάντα μαζί σου, δεν διάβασε τον κώδικα.',
  'Πριν ζητήσεις το επόμενο feature, κλείσε το προηγούμενο tab.',
  'Κάθε νεκρό pixel ήταν κάποτε μια πολύ καλή ιδέα.',
  'Το bug δεν κρύβεται. Περιμένει την Παρασκευή.',
)


def is_on(user_db):
  """Whether the eggs are there for whoever is looking (None: a visitor)."""
  return not ADMINS_ONLY or bool(user_db and user_db.active and user_db.admin)


def bagel(match_db):
  """Whether the loser of this match takes a bagel home."""
  return bool(
    (match_db.player2_sets == 0 and match_db.player1_sets >= BAGEL_SETS)
    or BAGEL_COMMENT.search(match_db.comments or '')
  )


def rabbit_is_out(now):
  """On Wednesdays from 22:00 Greek time, for as long as a meeting of the
  Agents would be on."""
  return meetings.slot_start(clubs.AGENTS, now) <= now


def shaman_says(now):
  week = meetings.to_local(now - meetings.STILL_ON).isocalendar().week
  return SHAMAN_SAYS[week % len(SHAMAN_SAYS)]


@ndb.transactional()
def found(user_key, egg, day):
  """Notes the day a member first found an egg. True when it was the last one:
  the page of those who found them all opens, for good, also if more eggs come."""
  user_db = user_key.get()
  if not user_db or egg not in EGGS or egg in (user_db.eggs or {}):
    return False
  user_db.eggs = {**(user_db.eggs or {}), egg: day.isoformat()}
  last = not user_db.eggs_all and all(name in user_db.eggs for name in EGGS)
  if last:
    user_db.eggs_all = datetime.utcnow()
  user_db.put()
  return last


def found_by(user_db):
  """[(what, day)] of a member, the first find first, for the admin."""
  days = sorted((user_db.eggs or {}).items(), key=lambda item: item[1])
  return [(EGGS[egg].name, date.fromisoformat(day)) for egg, day in days if egg in EGGS]


def can_open(user_db):
  """The hidden page: whoever found them all, and the admins."""
  if not user_db or not user_db.active or not is_on(user_db):
    return False
  return bool(user_db.eggs_all or user_db.admin)


def finders(user_dbs):
  """Those who found them all, the first one first."""
  return sorted((db for db in user_dbs if db.active and db.eggs_all), key=lambda db: db.eggs_all)
