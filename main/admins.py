"""Two admins at least, three at most (Lipis, 2026-12-27).

The club has to go on whoever is in charge, so there is always a second person
who can step in, and never so many that nobody knows who is looking after it.

Only an admin who has signed in with Google can step in, so only those count
for the two. All the active ones count for the three.

A change is refused only when it makes things worse. A new club starts with one
admin and an old one may have more than three: they can still change anything
else, and the Admin home says what is missing.
"""

LEAST = 2
MOST = 3

TOO_FEW = (
  'There are always two admins. Make somebody else an admin first, and wait until they '
  'have signed in.'
)
TOO_MANY = 'There are never more than three admins. Take it off somebody else first.'


def is_on(user_db):
  return bool(user_db.active and user_db.admin)


def can_step_in(user_db):
  return is_on(user_db) and user_db.email_locked


def refusal(user_dbs, after):
  """Why a change can't happen, '' if it can. user_dbs: the admins as they are
  now. after: {key: (is_on, can_step_in)} of whoever changes, once it's done."""
  before = {db.key: (is_on(db), can_step_in(db)) for db in user_dbs}
  then = {**before, **after}

  def count(states, what):
    return sum(1 for state in states.values() if state[what])

  if count(then, 0) > max(MOST, count(before, 0)):
    return TOO_MANY
  if count(then, 1) < min(LEAST, count(before, 1)):
    return TOO_FEW
  return ''


def has_room(user_dbs):
  return sum(1 for db in user_dbs if is_on(db)) < MOST


def note(user_dbs):
  """What the Admin home says when the number is off: (title, text), or None.
  A club of one or two people can wait."""
  active_dbs = [db for db in user_dbs if db.active]
  on_dbs = [db for db in active_dbs if db.admin]
  waiting = [db.nickname or db.name for db in on_dbs if not can_step_in(db)]
  if len(on_dbs) > MOST:
    return (
      'There are %d admins.' % len(on_dbs),
      'Three at most: decide who stays and take it off the rest.',
    )
  if len(active_dbs) <= 2 or len(on_dbs) - len(waiting) >= LEAST:
    return None
  if waiting:
    return (
      "You're the only admin who has signed in.",
      'Ask %s to sign in with Google, so that somebody can step in for you.' % ' or '.join(waiting),
    )
  return (
    "You're the only admin.",
    'There should always be two. Make another member admin, so that somebody can step in for you.',
  )
