"""Poures clubs a member can belong to, and the Founder tag.

Keys are stored on User.clubs, so never rename one. Names are Greek source
text with English in i18n.EN, the same as the History page clubs.
"""

import sys

TENNIS = 'tennis'
CHESS = 'chess'
AGENTS = 'agents'
WARCRAFT = 'warcraft3'
MARATHON = 'marathon'
CYCLING = 'cycling'
POKER = 'poker'
# Clubs whose personal records come from Garmin Connect (garmin_club.py).
GARMIN = (MARATHON, CYCLING)

# (key, icon, name); icon is main/static/img/clubs/<icon>.svg
# Tennis, poker, chess, agents, the endurance ones, Warcraft III last, and
# after it the clubs with no page yet (Lipis, 2026-12-22, issue 244). The
# club's main activity (Config.main_club) always moves to the front, see
# ordered().
CLUBS = [
  (TENNIS, 'tennis', 'Τένις'),
  (POKER, 'poker', 'Πόκερ'),
  (CHESS, 'chess', 'Σκάκι'),
  (AGENTS, 'agents', 'Agents'),
  (MARATHON, 'marathon', 'Μαραθώνιος'),
  (CYCLING, 'cycling', 'Ποδήλατο'),
  (WARCRAFT, 'warcraft', 'Warcraft III'),
  ('padel', 'padel', 'Padel'),
  ('beach-volley', 'beach-volley', 'Beach volley'),
  ('3on3', '3on3', '3 on 3'),
]

KEYS = [key for key, _, _ in CLUBS]

# Each member email switch (User.email_*) and the club it belongs to: the
# profile only shows a switch to members of its club (Lipis, 2026-12-19).
EMAILS = [
  ('email_match', TENNIS),
  ('email_weekly', TENNIS),
  ('email_challenge', TENNIS),
  ('email_slam', TENNIS),
]
DEFAULT_MAIN = TENNIS


def main():
  """The club's main activity (Admin > Config), tennis until set otherwise."""
  # Never import config from here: plain modules (and their tests) use this too.
  config = sys.modules.get('config')
  loaded = config is not None and getattr(config, 'CONFIG_DB_LOADED', False)
  key = getattr(config.CONFIG_DB, 'main_club', None) if loaded else None
  return key if key in KEYS else DEFAULT_MAIN


def main_club():
  """(key, icon, name) of the main activity."""
  key = main()
  return next(club for club in CLUBS if club[0] == key)


def ordered(items, main_key=None, key=lambda item: item[0]):
  """items (club keys or tuples that start with one) in club order, the main
  activity first. Unknown keys keep their place after the known ones."""
  main_key = main_key or main()
  rank = dict((k, i + 1) for i, k in enumerate(KEYS))
  rank[main_key] = 0
  return sorted(items, key=lambda item: rank.get(key(item), len(KEYS) + 1))


def clean(keys, owns=()):
  """Known club keys in list order; every owner is in the clubs they own.
  Tennis is the ranking: a member in the Tennis club is on it (Lipis,
  2026-12-19, "remove the player notion and deal with that per club")."""
  keys = set(keys or []) | set(owns or [])
  return [key for key in KEYS if key in keys]


def runs(user_db, key):
  """Does this member run the club like its captain? Its owner does, and so
  does every founder, for every club but Tennis (Lipis, 2026-12-22, issue
  246). Tennis is the ranking and stays with its own captain. Admins can do
  anything anyway: that's for the caller to add."""
  if not user_db or not user_db.active or key not in KEYS:
    return False
  if key in (user_db.owns or []):
    return True
  return bool(user_db.founder) and key != TENNIS


def owners(user_dbs):
  """{club key: member} from the members' User.owns; one owner per club, the
  first one wins if the data ever disagrees."""
  found = {}
  for user_db in user_dbs:
    for key in clean(user_db.owns):
      found.setdefault(key, user_db)
  return found


def member_order(member_dbs, club, rank=None):
  """A club's plain member list (not a ranking): its captain always first,
  then founders, the rest, and Prospects last (Lipis, 2026-12-22). Inside each
  group by rank(member) where the club has something to sort by, then by name."""

  def key(user_db):
    captain = club in (getattr(user_db, 'owns', None) or [])
    prospect = bool(getattr(user_db, 'prospect', False))
    founder = bool(getattr(user_db, 'founder', False))
    return (
      0 if captain else 3 if prospect else 1 if founder else 2,
      rank(user_db) if rank else 0,
      (user_db.nickname or user_db.name or '').lower(),
    )

  return sorted(member_dbs, key=key)


# ls -l permissions on the Agents page (Lipis, 2026-12-22), by the member's
# group there: who writes is who runs the club, see runs().
LS_MODES = {
  'captain': '-rwxrwxrwx',
  'founders': '-rwxrwxr-x',
  'members': '-rwxr-xr-x',
  'prospects': '-r-xr--r--',
}


def ls_group(user_db, club):
  """A member's Unix-style group in a club, the same groups as member_order()."""
  if club in (user_db.owns or []):
    return 'captain'
  if user_db.prospect:
    return 'prospects'
  return 'founders' if user_db.founder else 'members'


def ls_row(user_db, club, today):
  """A member as a line of `ls -l`: links are their clubs, size is their days
  on the site."""
  group = ls_group(user_db, club)
  joined = user_db.created.date() if user_db.created else today
  return {
    'member': user_db,
    'mode': LS_MODES[group],
    'clubs': len(clean(user_db.clubs, owns=user_db.owns)),
    'group': group,
    'days': max((today - joined).days, 0),
    'joined': joined,
  }


def emails_for(club_keys):
  """The User.email_* switches a member of these clubs gets to pick."""
  return [field for field, club in EMAILS if club in club_keys]


def all_clubs():
  """CLUBS with the main activity first."""
  return ordered(CLUBS)


def choices():
  return [(key, name) for key, _, name in all_clubs()]


def founder_emails(text):
  """Admin config text (commas, spaces or new lines) -> sorted lower-case emails."""
  parts = (text or '').replace(',', ' ').replace(';', ' ').split()
  return sorted(set(p.strip().lower() for p in parts if '@' in p))
