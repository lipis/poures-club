"""Upcoming birthdays (Lipis, 2026-12-22, issue 245): a card on the homepage
for every signed-in member, never for visitors.

Day and month only. The year a member was born, and so their age, never
leaves their own profile and the admin's edit page: nothing here returns it,
and no page, email or share image may work it out.
"""

# How far ahead the members' card looks, and the most it lists.
DAYS = 14
MOST = 6


def upcoming(user_dbs, today, days=DAYS, most=MOST):
  """[(day, days away, member)] for the active members with a birthday in
  the next `days` days (today counts), soonest first."""
  found = []
  for user_db in user_dbs:
    day = user_db.next_birthday(today) if user_db.active else None
    if day and (day - today).days <= days:
      found.append((day, (day - today).days, user_db))
  found.sort(key=lambda row: (row[0], (row[2].nickname or row[2].name or '').lower()))
  return found[:most] if most else found
