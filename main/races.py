# coding: utf-8
"""Warcraft III races of the founders.

Poures started in 2002 at the Dec internet café during the Warcraft III
launch, so every founder in the Warcraft III club gets the race they played.
Only the admin sets it (Admin > Users > edit); the founder can't change it
(Lipis, 2026-12-19).

Keys are stored on User.race, so never rename one. The names are the game's
own and stay the same in Greek and English.
"""

import clubs

# (key, icon, name, colour); icon is a Bootstrap Icon, colour an Open Color
# hue used by the .race-<key> styles.
RACES = [
  ('human', u'shield-fill', u'Human', u'blue'),
  ('orc', u'hammer', u'Orc', u'red'),
  ('undead', u'snow2', u'Undead', u'grape'),
  ('nightelf', u'moon-stars-fill', u'Night Elf', u'indigo'),
  ('random', u'shuffle', u'Random', u'gray'),
]

KEYS = [key for key, _, _, _ in RACES]


def can_have(founder, club_keys):
  """Only founders in the Warcraft III club have a race."""
  return bool(founder) and clubs.WARCRAFT in (club_keys or [])


def clean(key, allowed=True):
  """A known race key, or '' (unknown, empty, or not allowed a race)."""
  if not allowed:
    return ''
  key = (key or '').strip().lower()
  return key if key in KEYS else ''


def get(key):
  """(key, icon, name, colour) of a race, or None."""
  for race in RACES:
    if race[0] == key:
      return race
  return None


def choices():
  return [('', 'None')] + [(key, name) for key, _, name, _ in RACES]
