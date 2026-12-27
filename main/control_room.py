"""The Admin home as the control room of the whole club (Lipis, 2026-12-24):
who is in, what is coming up, what went on lately and how each club is doing.
Tennis is one of the clubs here, not the page.

Everything works on what the caller has already loaded."""

from datetime import timedelta

import clubs

DAYS = 30  # what counts as lately


def people(user_dbs, now):
  """The numbers about the members. An inactive one only counts as gone."""
  active = [db for db in user_dbs if db.active]
  return {
    'members': len(active),
    'new': sum(1 for db in active if db.created >= now - timedelta(days=DAYS)),
    'waiting': sum(1 for db in active if not db.auth_ids),
    'app': sum(1 for db in active if db.app_installed),
    'no_birthday': sum(1 for db in active if not db.birthday),
    'no_phone': sum(1 for db in active if not db.phone),
  }


# An event is live while it happens (tonight's table), planned until then, and
# running when it goes on for weeks (a Slam): that one never hides the rest.
STATES = ('live', 'planned', 'running')


def event(club, what, when, url, state='planned'):
  return {'club': club, 'what': what, 'when': when, 'url': url, 'state': state}


def in_order(events):
  return sorted(events, key=lambda row: (STATES.index(row['state']), row['when']))


def next_of(events):
  """{club key: its next event}."""
  found = {}
  for row in in_order(events):
    found.setdefault(row['club'], row)
  return found


def lately(whens, now):
  """How many of these times fall in the last DAYS days."""
  return sum(1 for when in whens if when and now - timedelta(days=DAYS) <= when <= now)


def club_rows(user_dbs, coming, last, at_door):
  """Every club with its members, its owner, its next event and when it last
  had one. `coming` is next_of(), `last` is {club key: date}, `at_door` is how many
  wait to be let in (invites.waiting()). A club with nobody in or at it stays out."""
  active = [db for db in user_dbs if db.active]
  owners = clubs.owners(active)
  rows = []
  for key, icon, name in clubs.CLUBS:
    members = sum(1 for db in active if key in db.club_tags_keys())
    if members or key in at_door:
      rows.append(
        {
          'key': key,
          'icon': icon,
          'name': name,
          'members': members,
          'at_door': at_door.get(key, 0),
          'owner': owners.get(key),
          'next': coming.get(key),
          'last': last.get(key),
        }
      )
  return rows
