# coding: utf-8
"""Countries a member can live in (User.country), in this order.

Keys are ISO codes stored on User.country and used for the flag-icons flag
(fi fi-<key>), so never rename one. Names are Greek source text with English
in i18n.EN.
"""

COUNTRIES = [
  ('gr', u'Ελλάδα'),
  ('cy', u'Κύπρος'),
  ('dk', u'Δανία'),
  ('de', u'Γερμανία'),
  ('ch', u'Ελβετία'),
]

KEYS = [key for key, _ in COUNTRIES]
NAMES = dict(COUNTRIES)


def clean(key):
  """A known country key, or '' for none."""
  key = (key or '').strip().lower()
  return key if key in NAMES else ''


def choices():
  return [('', u'—')] + COUNTRIES


def name(key):
  return NAMES.get(key, u'')
