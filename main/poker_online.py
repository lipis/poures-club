"""The name a Poker member plays with online, so that the others can find them at
the tables (Lipis, 2026-12-27).

One site, PokerStars or GGPoker, and one name on it. Picking the other site takes
the place of the first, so nobody ever has both. The Poker page asks its members
until they answer (control/club_join.py), and their profile has it too. "I don't
play online" is an answer like any other: nobody asks them again.

Nothing here can look a name up on the site, so it stays as they typed it.

Whoever knows a name can also find out what it wins and loses: there are pages that
follow the online tables. So the names are for whoever sees the club's money
(poker_store.sees_money_page), and your own is for you too. They are never on a
member's page, in a share picture or in the API.

Plain module: no App Engine imports.
"""

import re

import clubs

# (key, icon, name): the two we play on.
SITES = [
  ('pokerstars', 'suit-spade-fill', 'PokerStars'),
  ('ggpoker', 'suit-diamond-fill', 'GGPoker'),
]
KEYS = [key for key, _, _ in SITES]
# They said they don't play online.
NOWHERE = 'none'
LONGEST = 40
AN_EMAIL = re.compile(r'[^@\s]+@[^@\s]+\.[^@\s]+')


def site_name(site):
  """'PokerStars' for 'pokerstars', '' for no site."""
  return next((name for key, _, name in SITES if key == site), '')


def username_filter(username):
  """What they typed, with single spaces in it and none around it."""
  return ' '.join((username or '').split())


def problem(username):
  """What is wrong with a name, in Greek (i18n.py has the rest), or None."""
  if len(username) > LONGEST or not username.isprintable():
    return 'Δεν μοιάζει με όνομα παίχτη.'
  if AN_EMAIL.fullmatch(username):
    return 'Αυτό είναι email. Βάλε το όνομα που βλέπουν οι άλλοι στο τραπέζι.'
  return None


def asks(user_db):
  """Whether the Poker page still has to ask this member."""
  return bool(user_db and clubs.POKER in user_db.club_tags_keys() and not user_db.poker_site)


def answer(user_db, site, username):
  """(site, username) to keep, from what they picked and typed. A name they
  emptied counts as an answer: the question doesn't come back."""
  if site in KEYS and username:
    return site, username
  if site == NOWHERE or (user_db.poker_username and not username):
    return NOWHERE, ''
  return user_db.poker_site, user_db.poker_username


def by_site(member_dbs):
  """[(site, icon, name, members)] of those who gave a name, in the order they
  came, without a site that nobody plays on."""
  rows = [
    (key, icon, name, [db for db in member_dbs if db.poker_site == key and db.poker_username])
    for key, icon, name in SITES
  ]
  return [row for row in rows if row[3]]
