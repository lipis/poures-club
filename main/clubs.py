# coding: utf-8
"""Poures clubs a member can belong to, and the Founder tag.

Keys are stored on User.clubs, so never rename one. Names are Greek source
text with English in i18n.EN, the same as the History page clubs.

The clubs below are built in. The admin starts new ones in Admin > Clubs
(model.Club, control/club_start.py), which plugs them in through `loader`, so
this module stays plain Python and testable without App Engine.
"""

TENNIS = 'tennis'
CHESS = 'chess'

# (key, icon, name); icon is main/static/img/clubs/<icon>.svg, or a
# Bootstrap Icon ("bi-...") for the clubs the admin starts.
CLUBS = [
  (TENNIS, u'tennis', u'Τένις'),
  ('padel', u'padel', u'Padel'),
  ('beach-volley', u'beach-volley', u'Beach volley'),
  ('3on3', u'3on3', u'3 on 3'),
  ('marathon', u'marathon', u'Μαραθώνιος'),
  ('cycling', u'cycling', u'Ποδήλατο'),
  ('warcraft3', u'warcraft', u'Warcraft III'),
  (CHESS, u'chess', u'Σκάκι'),
  ('poker', u'poker', u'Πόκερ'),
]

KEYS = [key for key, _, _ in CLUBS]

# Returns [(key, icon, name)] of the clubs the admin started; set by
# control/club_start.py.
loader = None


def every():
  """[(key, icon, name)]: the built-in clubs, then the ones the admin started."""
  started = loader() if loader else []
  return CLUBS + [club for club in started if club[0] not in KEYS]


def keys():
  return [key for key, _, _ in every()]


def find(key):
  for club in every():
    if club[0] == key:
      return club
  return None


def clean(keys_, player=False, owns=()):
  """Known club keys in list order; everyone on the ranking plays tennis and
  every owner is in the clubs they own."""
  picked = set(keys_ or []) | set(owns or [])
  if player:
    picked.add(TENNIS)
  return [key for key in keys() if key in picked]


def owners(user_dbs):
  """{club key: member} from the members' User.owns; one owner per club, the
  first one wins if the data ever disagrees."""
  found = {}
  for user_db in user_dbs:
    for key in clean(user_db.owns):
      found.setdefault(key, user_db)
  return found


def choices():
  return [(key, name) for key, _, name in every()]


def is_bi(icon):
  """New clubs use a Bootstrap Icon instead of a drawn SVG."""
  return (icon or '').startswith('bi-')


# Icons the admin picks from for a new club (Bootstrap Icons).
ICONS = [
  'bi-trophy', 'bi-bicycle', 'bi-dribbble', 'bi-person-walking', 'bi-stopwatch',
  'bi-water', 'bi-tsunami', 'bi-snow', 'bi-tree', 'bi-compass', 'bi-backpack',
  'bi-bullseye', 'bi-controller', 'bi-joystick', 'bi-dice-5', 'bi-suit-spade',
  'bi-puzzle', 'bi-music-note-beamed', 'bi-mic', 'bi-film', 'bi-camera',
  'bi-palette', 'bi-book', 'bi-cup-hot', 'bi-cup-straw', 'bi-egg-fried',
  'bi-airplane', 'bi-car-front', 'bi-rocket-takeoff', 'bi-fire', 'bi-sun',
  'bi-moon-stars', 'bi-heart-pulse', 'bi-flag', 'bi-people', 'bi-award',
]


def slug(text, taken=()):
  """A new club's key from its English name: "Ski trips" -> "ski-trips",
  never one that's taken or that clashes with a built-in club."""
  import re
  base = re.sub(r'[^a-z0-9]+', '-', (text or '').lower()).strip('-')[:30].strip('-') or 'club'
  taken = set(taken) | set(KEYS) | {'everything', 'founders', 'all'}
  key, n = base, 2
  while key in taken:
    key = '%s-%d' % (base, n)
    n += 1
  return key


def founder_emails(text):
  """Admin config text (commas, spaces or new lines) -> sorted lower-case emails."""
  parts = (text or '').replace(',', ' ').replace(';', ' ').split()
  return sorted(set(p.strip().lower() for p in parts if '@' in p))
