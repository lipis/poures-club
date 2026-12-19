# coding: utf-8
"""Countries a member can live in (User.country), in this order.

ISO codes stored on User.country and used for the flag-icons flag
(fi fi-<key>), so never rename one. Public pages show the flag only
(Lipis: if you don't know the flag, you're not Poures); the profile picker
adds the name in the country's own language, whatever the site language.
"""

NATIVE = [
  ('gr', u'Ελλάδα'),
  ('cy', u'Κύπρος'),
  ('dk', u'Danmark'),
  ('de', u'Deutschland'),
  ('ch', u'Schweiz'),
]

COUNTRIES = [key for key, _ in NATIVE]
DEFAULT = 'gr'


def clean(key):
  """A known country key; Greece unless they picked another."""
  key = (key or '').strip().lower()
  return key if key in COUNTRIES else DEFAULT


def choices():
  return NATIVE
