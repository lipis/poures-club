"""Recent activity on the Admin home: what the members did, never what the
admins changed (Lipis, 2026-12-22). So no config or profile edits, and
nobody counts as joined until they have signed in themselves.

Everything goes by when it happened, not by when it was last saved: the Elo
calculation saves matches and members all the time."""

SIZE = 12


def events(matches=(), users=(), challenges=(), slams=(), nights=(), meetings=(), size=SIZE):
  """[{'when', 'kind', 'what', 'db'}], newest first. One tournament can be in
  it more than once: when it's new, when it's drawn and when it's won."""
  rows = []

  def add(kind, what, when, db):
    if when:
      rows.append({'when': when, 'kind': kind, 'what': what, 'db': db})

  for db in matches:
    add('matches', 'logged', db.created, db)
  for db in users:
    if db.connected:
      # The admin made the account; this is when they came in themselves.
      add('users', 'connected', db.connected, db)
    elif db.auth_ids:
      add('users', 'joined', db.created, db)
  for db in challenges:
    add('challenges', 'new', db.created, db)
    if db.status != 'open':
      add('challenges', db.status, db.answered, db)
  for db in slams:
    if not db.demo:
      add('slams', 'new', db.created, db)
      add('slams', 'drawn', db.draw_done, db)
      add('slams', 'finished', db.finished, db)
  for db in nights:
    if not db.demo and not db.private:
      add('poker', 'new', db.created, db)
      add('poker', 'finished', db.closed, db)
  for db in meetings:
    add('meetings', 'new', db.created, db)
  rows.sort(key=lambda row: row['when'], reverse=True)
  return rows[:size]
