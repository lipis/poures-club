"""Admin > Members: the quick views, their counts and the sort orders.

The club is a few dozen people, so the list loads everyone once and the
views and counts are worked out here instead of with datastore queries
(no extra indexes, and every chip can show its number).

Whoever comes from outside for somebody's team (teams.py) is no member: they have a
view of their own, and are in no other; only the search finds them from all of them. Whoever sits in a box is part of the Academy, so
while it is open that view has its name, and the members who sit in one are there too.
`staff` is the keys of those members (control/user.py), None while the Academy is closed.
"""

import datetime

import util

# (key, label, icon, test). icon is a club SVG name when it starts with
# 'club:', otherwise a Bootstrap Icons name. Main views always show.
MAIN = [
  ('all', 'Everyone', 'people', lambda u: True),
  ('tennis', 'Tennis players', 'club:tennis', lambda u: u.is_player),
  ('founders', 'Founders', 'club:everything', lambda u: u.founder),
  ('admins', 'Admins', 'shield-lock', lambda u: u.admin),
  ('lobby', 'In the lobby', 'door-closed', lambda u: u.active and u.in_lobby),
  ('teams', 'Teams', 'person-badge', lambda u: True),
]

# The 'teams' view while the Academy is open.
ACADEMY = 'Academy', 'mortarboard'

# Views that are a club's players: the list says so in its title and offers
# "Add player" (call a member to the club, or add someone new) instead of
# "New member". Tennis is the ranking today; padel can join the same way.
PLAYER_VIEWS = {
  'tennis': {
    'club': 'tennis',
    'icon': 'tennis',
    'title': 'Tennis players',
    'one': 'tennis player',
    'note': 'On the tennis ranking',
  },
}


def player_view(view):
  """The PLAYER_VIEWS entry for a view key, or None."""
  return PLAYER_VIEWS.get(view)


def addable(user_dbs, view):
  """Active members not yet in a player view's club, by name, for its
  "Add player" picker. Empty for other views."""
  if view not in PLAYER_VIEWS:
    return []
  test = _TESTS[view]
  out = [u for u in user_dbs if u.active and not u.outsider and not test(u)]
  return sorted(out, key=lambda u: ((u.nickname or u.name or '').lower(), (u.name or '').lower()))


# How long someone counts as a new sign-up, here and in the header's badge.
NEW_DAYS = 7


def new_since(now=None):
  return (now or datetime.datetime.utcnow()) - datetime.timedelta(days=NEW_DAYS)


def is_new(u):
  return bool(u.active and not u.outsider and u.signed_up and u.signed_up >= new_since())


# Things that want a look. They are rare, so they only show when someone
# is in them, on the side and quieter than the main views.
ATTENTION = [
  # The number in the header (control/user.py).
  ('new', 'New sign-ups', 'person-plus', is_new),
  # The admin made the account and they haven't come in yet.
  ('waiting', 'Never signed in', 'hourglass-split', lambda u: u.active and not u.auth_ids),
  ('no-google', 'No Google sign-in', 'google', lambda u: u.active and u.lost_sign_in),
  # Worth asking for: the birthday card and WhatsApp need them (issue 245).
  ('no-birthday', 'No birthday', 'cake2', lambda u: u.active and not u.birthday),
  ('no-phone', 'No phone', 'telephone-x', lambda u: u.active and not u.phone),
  # Saved before we checked them, and we can't tell what it should be.
  (
    'bad-phone',
    'Phone to fix',
    'telephone-minus',
    lambda u: u.active and u.phone and not util.is_valid_phone(u.phone),
  ),
  ('inactive', 'Inactive', 'slash-circle', lambda u: not u.active),
]

SORTS = [
  ('smart', 'Smart'),
  ('name', 'Name'),
  ('-elo', 'Elo'),
  ('-created', 'Newest'),
  ('-modified', 'Last changed'),
]
# The default keeps everyone in a fixed spot: who they are in the club
# decides the group, not who was edited last.
DEFAULT_SORT = 'smart'

# Smart order groups, top to bottom. Inactive wins over everything, then founders,
# then the rest of the tennis ranking.
GROUPS = [
  ('founders', 'Founders'),
  ('players', 'Players'),
  ('members', 'Members'),
  ('lobby', 'In the lobby'),
  ('inactive', 'Inactive'),
  ('teams', 'Teams'),
]


def _test(key, test):
  return lambda u: bool(u.outsider) == (key == 'teams') and test(u)


_TESTS = {key: _test(key, test) for key, _, _, test in MAIN + ATTENTION}

# Old links (dashboard, emails, bookmarks) used query filters.
_LEGACY = [
  ('clubs', 'tennis', 'tennis'),
  ('admin', 'true', 'admins'),
  ('active', 'false', 'inactive'),
  ('founder', 'true', 'founders'),
]


def pick_view(args):
  """The view key for request args: ?view=, or the old filter args."""
  view = (args.get('view') or '').strip().lower()
  if view in _TESTS:
    return view
  for name, value, key in _LEGACY:
    if (args.get(name) or '').strip().lower() == value:
      return key
  return 'all'


def pick_sort(order):
  return order if order in dict(SORTS) else DEFAULT_SORT


def _in_view(user_dbs, view, staff):
  test = _TESTS.get(view, _TESTS['all'])
  joins = staff if view == 'teams' and staff else ()
  return [u for u in user_dbs if test(u) or u.key in joins]


def chips(user_dbs, staff=None):
  """(main, attention): lists of dicts with key/label/icon/count. The lobby, the
  teams and the attention views only appear when someone is in them."""

  def build(views, keep_empty):
    out = []
    for key, label, icon, _ in views:
      if key == 'teams' and staff is not None:
        label, icon = ACADEMY
      count = len(_in_view(user_dbs, key, staff))
      if count or keep_empty(key):
        out.append({'key': key, 'label': label, 'icon': icon, 'count': count})
    return out

  return (
    build(MAIN, lambda key: key not in ('lobby', 'teams')),
    build(ATTENTION, lambda key: False),
  )


_OLD = datetime.datetime(1970, 1, 1)
_GROUP_INDEX = dict((key, i) for i, (key, _) in enumerate(GROUPS))
_GROUP_LABEL = dict(GROUPS)


def group_of(u):
  """The Smart order group key for a member."""
  if u.outsider:
    return 'teams'
  if not u.active:
    return 'inactive'
  if u.in_lobby:
    return 'lobby'
  if u.founder:
    return 'founders'
  if u.is_player:
    return 'players'
  return 'members'


def group_label(u):
  return _GROUP_LABEL[group_of(u)]


def labels(view, staff=None):
  """What each of a view stands under in the Smart order: a function of them. The Academy is
  one group, wherever they come from."""
  if view == 'teams' and staff is not None:
    return lambda u: ACADEMY[0]
  return group_label


def _name(u):
  return (u.nickname or u.name or '').lower()


def _smart_key(u):
  """Group, then players by ranking (rank, then Elo), then by name."""
  if u.is_player:
    within = (0, getattr(u, 'rank', None) or 1000, -(u.elo or 0))
  else:
    within = (1, 0, 0)
  return (_GROUP_INDEX[group_of(u)],) + within + (_name(u),)


def _sort_key(order):
  if order == 'smart':
    return _smart_key
  if order == 'name':
    return lambda u: ((u.nickname or u.name or '').lower(), (u.name or '').lower())
  if order == '-elo':
    return lambda u: (-(u.elo or 0), (u.nickname or u.name or '').lower())
  if order == '-created':
    return lambda u: u.created or _OLD
  return lambda u: u.modified or _OLD


def apply(user_dbs, view, order, staff=None):
  """Members in the view, sorted."""
  return _sorted(_in_view(user_dbs, view, staff), order)


def others(user_dbs, in_view, order):
  """Everybody who isn't in the view, sorted the same way."""
  keys = {u.key for u in in_view}
  return _sorted([u for u in user_dbs if u.key not in keys], order)


def _sorted(user_dbs, order):
  """Elo puts non-players last."""
  order = pick_sort(order)
  if order == '-elo':
    players = [u for u in user_dbs if u.is_player]
    others = [u for u in user_dbs if not u.is_player]
    return sorted(players, key=_sort_key(order)) + sorted(others, key=_sort_key('name'))
  return sorted(user_dbs, key=_sort_key(order), reverse=order in ('-created', '-modified'))
