"""The members' birthdays: a card on the homepage with the ones coming up
(Lipis, 2026-12-22, issue 245) and /birthdays/ with everyone's, month by month
(Lipis, 2026-12-23). For every member, and never for visitors or for whoever is still
in the lobby (User.in_lobby), whose own isn't there either.

Day and month only. The year a member was born, and so their age, never
leaves their own pages and the admins': nothing here returns it, and no other
page, email or share image may work it out. The one exception is theirs to
make: whoever opens their worlds on Panta Rhei (panta_rhei.can_visit).
"""

# How far ahead the members' card looks, and the most it lists.
DAYS = 14
MOST = 6


def can_see(user_db):
  return bool(user_db) and not user_db.in_lobby


def _name(user_db):
  return (user_db.nickname or user_db.name or '').lower()


def upcoming(user_dbs, today, days=DAYS, most=MOST):
  """[(day, days away, member)] for the active members with a birthday in
  the next `days` days (today counts), soonest first."""
  found = []
  for user_db in user_dbs:
    day = user_db.next_birthday(today) if user_db.active and not user_db.in_lobby else None
    if day and (day - today).days <= days:
      found.append((day, (day - today).days, user_db))
  found.sort(key=lambda row: (row[0], _name(row[2])))
  return found[:most] if most else found


def by_month(user_dbs, today):
  """[(month, [(days away, member)])] for every active member
  with a birthday. This month comes first and the year goes round from there;
  months without a birthday are left out."""
  months = {}
  for user_db in user_dbs:
    if user_db.active and user_db.birthday and not user_db.in_lobby:
      away = (user_db.next_birthday(today) - today).days
      months.setdefault(user_db.birthday.month, []).append((away, user_db))
  for rows in months.values():
    rows.sort(key=lambda row: (row[1].birthday.day, _name(row[1])))
  return sorted(months.items(), key=lambda item: (item[0] - today.month) % 12)
