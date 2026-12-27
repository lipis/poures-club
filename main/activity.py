"""Recent activity on the Admin home: what the members did, never what the
admins changed (Lipis, 2026-12-22). So no config or profile edits, and
nobody counts as joined until they have signed in themselves. The one thing the
site does itself is here too: ending the poker nights nobody closed (Lipis,
2026-12-25). An invitation only night isn't here before it ends: the page
leaves it out (control/admin.py).

Everything goes by when it happened, not by when it was last saved: the Elo
calculation saves matches and members all the time."""

SIZE = 12


def events(
  matches=(),
  users=(),
  bets=(),
  slips=(),
  slams=(),
  nights=(),
  deleted_nights=(),
  meetings=(),
  size=SIZE,
):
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
  for db in bets:
    add('bets', 'new', db.created, db)
    if db.status == 'chicken':
      add('bets', 'chicken', db.answered, db)
    elif db.answered and db.answered != db.put_on:
      add('bets', 'agreed', db.answered, db)
    add('bets', 'on', db.put_on, db)
  for db in slips:
    add('slips', 'new', db.created, db)
    if db.taker_key:
      for go in db.goes:
        add('slips', 'taken' if go is db.goes[0] else 'comeback', go.at, db)
    add('slips', 'eaten', db.eaten, db)
  for db in slams:
    if not db.demo:
      add('slams', 'new', db.created, db)
      add('slams', 'drawn', db.draw_done, db)
      add('slams', 'finished', db.finished, db)
  for db in nights:
    if not db.demo:
      add('poker', 'new', db.created, db)
      if not db.forgotten:
        add('poker', 'finished', db.closed, db)
    if db.forgotten:
      add('poker', 'forgotten', db.closed, db)
  for db in deleted_nights:
    if not db.user_key:  # by the site: nobody played (poker_store.close_forgotten())
      add('poker', 'unplayed', db.created, db.night)
  for db in meetings:
    add('meetings', 'new', db.created, db)
  rows.sort(key=lambda row: row['when'], reverse=True)
  return rows[:size]
