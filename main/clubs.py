# coding: utf-8
"""Poures clubs a member can belong to, and the Founder tag.

Keys are stored on User.clubs, so never rename one. Names are Greek source
text with English in i18n.EN, the same as the History page clubs.
"""

TENNIS = 'tennis'

# (key, icon, name)
CLUBS = [
  (TENNIS, u'🎾', u'Τένις'),
  ('beach-volley', u'🏐', u'Beach volley'),
  ('3on3', u'🏀', u'3 on 3'),
  ('marathon', u'🏃', u'Μαραθώνιος'),
  ('cycling', u'🚴', u'Ποδήλατο'),
  ('warcraft3', u'🎮', u'Warcraft III'),
  ('chess', u'♟️', u'Σκάκι'),
  ('poker', u'♠️', u'Πόκερ'),
]

KEYS = [key for key, _, _ in CLUBS]


def clean(keys, player=False):
  """Known club keys in list order; everyone on the ranking plays tennis."""
  keys = set(keys or [])
  if player:
    keys.add(TENNIS)
  return [key for key in KEYS if key in keys]


def choices():
  return [(key, name) for key, _, name in CLUBS]


def founder_emails(text):
  """Admin config text (commas, spaces or new lines) -> sorted lower-case emails."""
  parts = (text or '').replace(',', ' ').replace(';', ' ').split()
  return sorted(set(p.strip().lower() for p in parts if '@' in p))
