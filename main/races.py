# coding: utf-8
"""Warcraft III races of the founders.

Poures started in 2002 at the Dec internet café during the Warcraft III
launch. Every member of the Warcraft III club picks the race they play on
their profile; the admin can set it too (Lipis, 2026-12-19).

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

# The best-known hero of each race, drawn (not copied) in
# main/static/img/races/<key>.svg; Random gets a swamp creep.
HEROES = {
  'human': u'Paladin',
  'orc': u'Blademaster',
  'undead': u'Death Knight',
  'nightelf': u'Demon Hunter',
  'random': u'Creep',
}

KEYS = [key for key, _, _, _ in RACES]


def can_have(club_keys):
  """Only members of the Warcraft III club have a race."""
  return clubs.WARCRAFT in (club_keys or [])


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
  return [(key, name) for key, _, name, _ in RACES]
