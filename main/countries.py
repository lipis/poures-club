"""Countries a member can live in (User.country), in this order.

ISO codes stored on User.country and used for the flag-icons flag
(fi fi-<key>), so never rename one. Nobody else sees where a member lives;
the profile picker adds the name in the country's own language, whatever the
site language.

A new one also needs its airport (summit_cities.HOMES) and the language of its
name (profile/profile.html).
"""

NATIVE = [
  ('gr', 'Ελλάδα'),
  ('cy', 'Κύπρος'),
  ('dk', 'Danmark'),
  ('de', 'Deutschland'),
  ('ch', 'Schweiz'),
  ('es', 'España'),
  ('sg', 'Singapore'),
]

COUNTRIES = [key for key, _ in NATIVE]
DEFAULT = 'gr'


def clean(key):
  """A known country key; Greece unless they picked another."""
  key = (key or '').strip().lower()
  return key if key in COUNTRIES else DEFAULT


def choices():
  return NATIVE
