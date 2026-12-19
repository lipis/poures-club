# coding: utf-8
"""Poures clubs a member can belong to, and the Founder tag.

Keys are stored on User.clubs, so never rename one. Names are Greek source
text with English in i18n.EN, the same as the History page clubs.
"""

TENNIS = 'tennis'
CHESS = 'chess'
AGENTS = 'agents'

# (key, icon, name); icon is main/static/img/clubs/<icon>.svg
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
  (AGENTS, u'agents', u'Agents'),
]

KEYS = [key for key, _, _ in CLUBS]


def clean(keys, owns=()):
  """Known club keys in list order; every owner is in the clubs they own.
  Tennis is the ranking: a member in the Tennis club is on it (Lipis,
  2026-12-19, "remove the player notion and deal with that per club")."""
  keys = set(keys or []) | set(owns or [])
  return [key for key in KEYS if key in keys]


def owners(user_dbs):
  """{club key: member} from the members' User.owns; one owner per club, the
  first one wins if the data ever disagrees."""
  found = {}
  for user_db in user_dbs:
    for key in clean(user_db.owns):
      found.setdefault(key, user_db)
  return found


def choices():
  return [(key, name) for key, _, name in CLUBS]


def founder_emails(text):
  """Admin config text (commas, spaces or new lines) -> sorted lower-case emails."""
  parts = (text or '').replace(',', ' ').replace(';', ' ').split()
  return sorted(set(p.strip().lower() for p in parts if '@' in p))
