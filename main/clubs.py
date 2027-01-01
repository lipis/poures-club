"""Poures clubs a member can belong to, and the Founder tag.

Keys are stored on User.clubs, so never rename one. Names are Greek source
text with English in i18n.EN, the same as the History page clubs.
"""

import mentors

TENNIS = 'tennis'
CHESS = 'chess'
AGENTS = 'agents'
WARCRAFT = 'warcraft3'
MARATHON = 'marathon'
CYCLING = 'cycling'
TRAILS = 'trails'
# Skiing and snowboarding, under one name and with nothing that tells them apart.
SNOW = 'snow'
BULLDOGS = 'bulldogs'
STUDIO = 'studio'
POKER = 'poker'
# Clubs with the personal records of their members' watches (garmin_club.py, trails.py).
GARMIN = (MARATHON, CYCLING, TRAILS)
# Nobody can ask to get into these: a member invites them and the captain has the last
# word (invites.py).
BY_INVITATION = (AGENTS,)

# (key, icon, name); icon is main/static/img/clubs/<icon>.svg
# Tennis, poker, chess, agents, the endurance ones and the snow, the pub to sit down after them, the
# Studio with its bands, Warcraft III last, and after it the clubs with no page yet (Lipis,
# 2026-12-22, issue 244). Tennis is the main event and always leads.
CLUBS = [
  (TENNIS, 'tennis', 'Τένις'),
  (POKER, 'poker', 'Πόκερ'),
  (CHESS, 'chess', 'Σκάκι'),
  (AGENTS, 'agents', 'Agents'),
  (MARATHON, 'marathon', 'Μαραθώνιος'),
  (CYCLING, 'cycling', 'Ποδήλατο'),
  (TRAILS, 'trails', 'Trails'),
  (SNOW, 'snow', 'Χιόνι'),
  (BULLDOGS, 'bulldogs', 'Bulldogs'),
  (STUDIO, 'studio', 'Studio'),
  (WARCRAFT, 'warcraft', 'Warcraft III'),
  ('padel', 'padel', 'Padel'),
  ('beach-volley', 'beach-volley', 'Beach volley'),
  ('3on3', '3on3', '3 on 3'),
]

KEYS = [key for key, _, _ in CLUBS]

# What goes on in these stays in them (Lipis, 2026-12-30: "very private, only for those
# who play"). Who is in, what they call them there and how they do is only for whoever is
# in too, and the rest of us find a door (poker_store.py). A visitor doesn't even hear that
# there is one ("nothing public"): no page, no list, no picture, no word. What they do have is
# the page of its chips, which says nothing about it (control/poures_chips.py).
CLOSED = (POKER,)


def in_public(keys):
  """What of these everybody may know: all but the closed ones."""
  return [key for key in keys if key not in CLOSED]


# Nobody can ask to get into these either, for as long as they are in here: they were all
# locked for three days, and since 2026-12-30 anybody asks and the captain says yes or no
# (invites.py). LOCKED = tuple(KEYS) shuts every door again.
LOCKED = ()


def is_locked(key):
  return key in LOCKED


def any_open():
  """Whether there is a club somebody can ask to get into."""
  return any(not is_locked(key) and key not in BY_INVITATION for key in KEYS)


def ordered(items, key=lambda item: item[0]):
  """items (club keys or tuples that start with one) in club order. Unknown
  keys keep their place after the known ones."""
  rank = {k: i for i, k in enumerate(KEYS)}
  return sorted(items, key=lambda item: rank.get(key(item), len(KEYS)))


def clean(keys, owns=()):
  """Known club keys in list order; every owner is in the clubs they own.
  Tennis is the ranking: a member in the Tennis club is on it (Lipis,
  2026-12-19, "remove the player notion and deal with that per club")."""
  keys = set(keys or []) | set(owns or [])
  return [key for key in KEYS if key in keys]


def runs(user_db, key):
  """Does this member run the club like its captain? Its owner does, a new one once
  they have signed for it (training.py), and so does every founder, for every
  club, in it or not: whatever a captain can do, a founder can do too (Lipis,
  2026-12-25). What only the admins do is not part of it. Admins can do anything
  anyway: that's for the caller to add."""
  if not user_db or not user_db.active or key not in KEYS:
    return False
  return bool(user_db.founder or key in user_db.open_clubs)


def owners(user_dbs):
  """{club key: member}, of whoever has signed for theirs (User.open_clubs); one owner per
  club, the first one wins if the data ever disagrees."""
  found = {}
  for user_db in user_dbs:
    for key in user_db.open_clubs:
      found.setdefault(key, user_db)
  return found


def member_order(member_dbs, club, rank=None):
  """A club's plain member list (not a ranking): its captain always first,
  then founders, and the rest (Lipis, 2026-12-22). Inside each group by
  rank(member) where the club has something to sort by, then by name."""

  def key(user_db):
    captain = club in (getattr(user_db, 'open_clubs', None) or [])
    founder = bool(getattr(user_db, 'founder', False))
    return (
      0 if captain else 1 if founder else 2,
      rank(user_db) if rank else 0,
      (user_db.nickname or user_db.name or '').lower(),
    )

  return sorted(member_dbs, key=key)


# A club's other name, for its own page only: every list keeps the first one
# (Lipis, 2026-12-22, issue 233).
SECOND_NAMES = {AGENTS: 'Dead Pixel Society'}

# ls -l permissions on the Agents page (Lipis, 2026-12-22), by the member's
# group there: who writes is who runs the club, see runs().
LS_MODES = {
  'root': '-rwxrwxrwx',
  'mentor': '-rwxrwxr-x',
  'founders': '-rwxrwxr-x',
  'members': '-rwxr-xr-x',
}


def ls_group(user_db, club):
  """A member's Unix-style group in a club, the same groups as member_order().
  The captain of the Agents is their root (captains.py)."""
  if club in (user_db.owns or []):
    return 'root'
  if mentors.is_mentor(user_db):
    return 'mentor'
  return 'founders' if user_db.founder else 'members'


def ls_row(user_db, club, today):
  """A member as a line of `ls -l`: links are their clubs, size is their days
  on the site."""
  import slam_store

  group = ls_group(user_db, club)
  joined = slam_store.local_date(user_db.created) or today
  return {
    'member': user_db,
    'mode': LS_MODES[group],
    'clubs': len(clean(user_db.clubs, owns=user_db.owns)),
    'group': group,
    'days': max((today - joined).days, 0),
    'joined': joined,
  }


def choices():
  return [(key, name) for key, _, name in CLUBS]
