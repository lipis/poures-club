"""The easter eggs that depend on data: the bagel and the white rabbit, and the
sub-3 (my_runs.py). The rest (the potato and its words) is all in
script/site/eggs.ts. Nothing on the site mentions any of them (Lipis,
2026-12-23). What each member has found is kept on their account and shows only
in Admin > Members."""

from datetime import date
from datetime import datetime
import collections
import re

from google.appengine.ext import ndb

import clubs
import meetings

# The eggs are there for everyone, visitors too (Lipis, 2026-12-24). True hides
# them again from all but the admins, except the photos in the tour: those open
# the hidden pages for all.
ADMINS_ONLY = False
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
  'big3': Egg('big3', 'Και οι τρεις μαζί. Η κουβέντα δεν έκλεισε.', '/big3/'),
  'goat': Egg('goat', 'Ο αδιαμφισβήτητος, στο σκάκι.', '/magnus/'),
  'jeans': Egg('jeans', 'Το τζιν που έγινε θέμα, και ο Magnus.', '/magnus/'),
  'deepblue': Egg('deepblue', 'Το μηχάνημα του 1997, και ο Kasparov.', '/kasparov/'),
  'allin': Egg('all in', 'Μάρκες παντού, και ο Gus.', '/gus/'),
  'nohumanislimited': Egg('no human is limited', 'Πέταλα παντού, και ο Eliud.', '/kipchoge/'),
  'malaga': Egg('malaga', 'Μπογιές παντού, και ο Pablo.', '/picasso/'),
  'milkshake': Egg('milkshake', 'Πετρέλαιο παντού, και ο Daniel.', '/day-lewis/'),
  'greedisgood': Egg('greedisgood', 'Βρέχει χρυσάφι, χωρίς εργάτες.', '/clubs/warcraft3/'),
  'whosyourdaddy': Egg('whosyourdaddy', 'Οι ιδρυτές σε god mode.', '/clubs/warcraft3/'),
  'teapot': Egg('The teapot', 'Το 418: τρία πατήματα στην τσαγιέρα γεμίζουν το ποτήρι.', '/418/'),
  'bagel': Egg('The bagel', 'Δίπλα στο μηδέν, σε ένα 3-0.', '/'),
  'sub3': Egg('The sub-3', 'Το πρόσωπο δίπλα στον μαραθώνιο κάτω από τρεις ώρες.', '/42195/'),
  'bet': Egg('A flag on a bet', 'Μια σημαία πάνω σε ένα στοίχημα.', '/stoixismash/'),
  'seat': Egg('The seat', 'Κάτω από το πρόσωπο απέναντι στον Gus.', '/clubs/poker/'),
  'rabbit': Egg('The white rabbit', 'Τετάρτη βράδυ, μετά τις 22:00.', '/clubs/agents/'),
}

# So many open the hidden page: about half of them (Lipis, 2026-12-24). A
# number, so that nobody is locked out again when more eggs come.
OPENS_AT = 7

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
  """Notes the day a member first found an egg. 'half' when it's the one that
  opens the hidden page, 'all' when it was the last one: who found them all
  stays on the list for good, also if more eggs come."""
  user_db = user_key.get()
  if not user_db or egg not in EGGS or egg in (user_db.eggs or {}):
    return None
  user_db.eggs = {**(user_db.eggs or {}), egg: day.isoformat()}
  last = not user_db.eggs_all and all(name in user_db.eggs for name in EGGS)
  if last:
    user_db.eggs_all = datetime.utcnow()
  user_db.put()
  if last:
    return 'all'
  return 'half' if count(user_db) == OPENS_AT else None


def count(user_db):
  return sum(egg in EGGS for egg in user_db.eggs or {})


# The personal pages (secret_pages.py) are eggs of their own kind: three taps on the
# photo of a member on their profile open theirs, if they have made it public (Lipis,
# 2026-12-27). They have their own count, as there are more of them all the time and a
# private one can't be found, so 'all of them' stays as it is without them.
PAGE = 'page:'
RUNS = 'runs'  # /42195/, which the sub-3 opens too


@ndb.transactional()
def note(user_key, find, day):
  """Notes the day of a find of another kind, one that starts with its own prefix."""
  user_db = user_key.get()
  if user_db and find not in (user_db.eggs or {}):
    user_db.eggs = {**(user_db.eggs or {}), find: day.isoformat()}
    user_db.put()


def days_of(user_db, kind):
  """{what: the day} of what they found of that kind."""
  return {
    egg.removeprefix(kind): date.fromisoformat(day)
    for egg, day in (user_db.eggs or {}).items()
    if egg.startswith(kind)
  }


def found_page(user_key, page, day):
  note(user_key, PAGE + page, day)


def pages_of(user_db):
  """{page: the day} of the personal pages they found."""
  days = days_of(user_db, PAGE)
  if RUNS not in days and 'sub3' in (user_db.eggs or {}):
    days[RUNS] = date.fromisoformat(user_db.eggs['sub3'])
  return days


def has_opened(user_db):
  """Whether a member has found enough for the hidden page and its badge."""
  return bool(user_db.eggs_all) or count(user_db) >= OPENS_AT


def found_by(user_db):
  """[(what, day)] of a member, the first find first, for the admin."""
  days = sorted((user_db.eggs or {}).items(), key=lambda item: item[1])
  return [(EGGS[egg].name, date.fromisoformat(day)) for egg, day in days if egg in EGGS]


def can_open(user_db):
  """The hidden page: whoever found half of them, and the admins."""
  if not user_db or not user_db.active or not is_on(user_db):
    return False
  return has_opened(user_db) or bool(user_db.admin)


def finders(user_dbs):
  """Those who found them all, the first one first."""
  return sorted((db for db in user_dbs if db.active and db.eggs_all), key=lambda db: db.eggs_all)


# The admin page with all of them: (section, what they have in common, its
# eggs as (egg, how to find it, what happens, other spellings)). A new egg
# needs its place here too.
GUIDE = (
  (
    'Taps',
    'No keyboard needed.',
    (
      ('potato', 'Tap the logo seven times, quickly.', 'It winks and asks for a password.', ()),
      ('tour', 'Tap a rival in the tour.', 'The hidden page of that player opens.', ()),
      ('bagel', 'Tap the bagel next to the loser of a match.', 'It rolls off the screen.', ()),
      ('teapot', 'Tap the teapot three times.', 'It pours until the glass is full.', ()),
      (
        'sub3',
        'Tap the face at the marathon under three hours, on the Marathon page.',
        'The page with every run of that member opens.',
        (),
      ),
      (
        'bet',
        'Tap the flag on a photo, on any of the bets (/stoixismash/).',
        'The page of the player from there opens. All the bets count as one egg.',
        (),
      ),
      (
        'seat',
        'After a poker night and the hand against Gus Hansen, tap the face that played it.',
        'It turns over: who really sat there in 2007. Not in the demo.',
        (),
      ),
    ),
  ),
  (
    'Tennis words',
    'Type them anywhere on the site, or give them to the potato as the password.',
    (
      ('vamos', '', 'Clay blows by and Rafa’s page opens.', ('βάμος',)),
      ('maestro', '', 'Grass blows by and Roger’s page opens.', ('μαέστρο',)),
      ('ajde', '', 'Hard court blows by and Nole’s page opens.', ('άιντε',)),
      ('2008', '', 'Rafa and Roger, the Wimbledon final.', ()),
      ('big3', '', 'All three of them on one page.', ('big three',)),
    ),
  ),
  (
    'Chess words',
    'The same way, with a chess board in the wind.',
    (
      ('goat', '', 'Magnus’s page opens: the undisputed one.', ()),
      ('jeans', '', 'Magnus’s page opens.', ()),
      ('deepblue', '', 'Kasparov’s page opens.', ()),
    ),
  ),
  (
    'Poker words',
    'The same way, with chips in the wind.',
    (('allin', '', 'Gus Hansen’s page opens.', ('all in', 'great dane')),),
  ),
  (
    'Marathon words',
    'The same way, with petals in the wind.',
    (
      (
        'nohumanislimited',
        '',
        'Eliud Kipchoge’s page opens.',
        ('no human is limited', '1:59:40', '15940'),
      ),
    ),
  ),
  (
    'Painting words',
    'The same way, with paint in the wind.',
    (('malaga', '', 'Picasso’s page opens.', ('μάλαγα', 'picasso', 'πικάσο', 'pablo')),),
  ),
  (
    'Film words',
    'The same way, with oil in the wind.',
    (('milkshake', '', 'Day-Lewis’s page opens.', ('μιλκσέικ', 'daylewis', 'day-lewis')),),
  ),
  (
    'Warcraft III words',
    'The old cheats, the same way.',
    (
      ('greedisgood', '', 'It rains gold on any page.', ()),
      ('whosyourdaddy', '', 'The founders turn gold on the Warcraft III page.', ()),
    ),
  ),
  (
    'On its own time',
    'Only there one night a week.',
    (
      (
        'rabbit',
        'Catch it on the Agents page, Wednesdays from 22:00 to 02:00.',
        'The shaman says a word, a new one every week. Only the Agents hear it.',
        (),
      ),
    ),
  ),
)
# The eggs that are a word to type.
WORDS = tuple(
  key for section, _intro, items in GUIDE if section.endswith('words') for key, *_more in items
)
# These words open the page of an egg: the egg itself is still to be found.
TEAPOT_WORDS = ('418', 'coffee', 'καφές')
