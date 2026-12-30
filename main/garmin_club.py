"""Personal records from Garmin Connect for the Marathon (running) and
Cycling clubs: one fun ranking per record.

Members put their Garmin Connect id on their profile (User.garmin). Garmin
has no open feed, so the records are a snapshot in garmin/records.json,
pulled from a signed-in Garmin Connect page and saved with
bin/garmin_snapshot.py. Only records a member shares are in it: no public,
no data. The two clubs share this flow; only the records, name and look
differ.

Whoever has an Apple Watch or Strava in the place of a Garmin brings a file
instead (watches.py). Their records are in the same rankings, in the same shape.
The Trails club has records of another kind, and trails.py does for them what this
does for the other two.
"""

import json
import os
import re
import zlib
from datetime import date

import i18n

RECORDS_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'garmin', 'records.json')

MARATHON = 'marathon'
CYCLING = 'cycling'

TIME = 'time'  # seconds, lower is better
DISTANCE = 'distance'  # metres, higher is better
CLIMB = 'climb'  # metres, higher is better
TOTAL = 'total'  # whole kilometres, higher is better

# Garmin's personal record types per club: (typeId, key, Greek name, kind).
# Same order as the Stats tab in the Garmin Connect app.
RECORDS = {
  MARATHON: [
    (1, '1k', '1 χλμ.', TIME),
    (2, 'mile', '1 μίλι', TIME),
    (3, '5k', '5 χλμ.', TIME),
    (4, '10k', '10 χλμ.', TIME),
    (5, 'half', 'Ημιμαραθώνιος', TIME),
    (6, 'marathon', 'Μαραθώνιος', TIME),
    (7, 'farthest', 'Η πιο μεγάλη διαδρομή', DISTANCE),
  ],
  CYCLING: [
    (11, '40k', '40 χλμ.', TIME),
    (9, 'climb', 'Η πιο μεγάλη ανάβαση', CLIMB),
    (8, 'farthest', 'Η πιο μεγάλη διαδρομή', DISTANCE),
  ],
}

EARTH = 40075  # kilometres around the equator
PICTURE = 3  # goes up when the look of the pages' pictures changes

THREE_HOURS = 3 * 60 * 60  # what a marathon has to be under, for sub_3()

# Metres of the timed records, for their pace or speed.
LENGTHS = {1: 1000.0, 2: 1609.344, 3: 5000.0, 4: 10000.0, 5: 21097.5, 6: 42195.0, 11: 40000.0}
SPORT = {type_id: club for club, rows in RECORDS.items() for type_id, _, _, _ in rows}

TYPE_IDS = sorted(type_id for rows in RECORDS.values() for type_id, _, _, _ in rows)

ACTIVITY_URL = 'https://connect.garmin.com/modern/activity/%s'
PROFILE_URL = 'https://connect.garmin.com/modern/profile/%s'

# A display name: the random id Garmin gives (0cccd7b1-ce44-...) or the
# name a member picked.
_id_re = re.compile(r'^[A-Za-z0-9._-]{2,64}$')
_url_re = re.compile(
  r'^(?:https?://)?(?:connect\.garmin\.com)/(?:modern|app)/profile/([^/?#]+)', re.I
)


def id_filter(value):
  """A Garmin Connect id from what a member typed: the id or a link to
  their profile."""
  value = (value or '').strip()
  match = _url_re.match(value)
  if match:
    value = match.group(1)
  return value.lstrip('@').strip().strip('/')


def is_valid_id(value):
  return bool(_id_re.match(value or ''))


def profile_url(garmin_id):
  return PROFILE_URL % garmin_id


###############################################################################
# The snapshot
###############################################################################
def snapshot(raw, today):
  """The records.json content from what Garmin answered: raw is
  {garmin id: [personal record dicts]}. Keeps only the records we rank and
  what we show of each one."""
  people = {}
  for garmin_id, prs in sorted((raw or {}).items()):
    records = {}
    for pr in prs or []:
      type_id = pr.get('typeId')
      if type_id not in TYPE_IDS or not pr.get('value'):
        continue
      when = (
        pr.get('activityStartDateTimeLocalFormatted') or pr.get('prStartTimeGmtFormatted') or ''
      )[:10]
      record = records[str(type_id)] = {
        'value': round(float(pr['value']), 1),
        'date': when,
        'activity': None,
        'name': '',
        'race': False,
      }
      # The record is on the public profile, but the activity it was set in
      # has its own privacy: only a public one gives its name, link, race
      # badge and numbers.
      if pr.get('access') != 'public':
        continue
      record['activity'] = pr.get('activityId') or None
      record['name'] = (pr.get('activityName') or '').strip()
      # The member marked the activity's event type as Race on Garmin.
      record['race'] = pr.get('eventType') == 'race'
      # The whole activity: distance, time and average heart rate.
      for key in ('distance', 'duration', 'hr'):
        if pr.get(key):
          record[key] = round(float(pr[key]), 1)
    people[garmin_id.lower()] = records
  return {'updated': today.isoformat(), 'people': people}


def snapshot_totals(raw):
  """The totals part of records.json: raw is {garmin id: {'lifetime': metres}}
  with only what the member's profile shows to everyone."""
  return {
    garmin_id.lower(): {'lifetime': round(float(totals['lifetime']))}
    for garmin_id, totals in sorted((raw or {}).items())
    if totals.get('lifetime')
  }


_cache = {}


def load(path=RECORDS_PATH):
  """The snapshot, read once per instance."""
  if path not in _cache:
    try:
      with open(path, encoding='utf-8') as text:
        _cache[path] = json.load(text)
    except OSError, ValueError:
      _cache[path] = {}
  return _cache[path]


def updated(data=None):
  data = load() if data is None else data
  try:
    return date(*[int(part) for part in data.get('updated', '').split('-')])
  except TypeError, ValueError:
    return None


###############################################################################
# Rankings
###############################################################################
def format_time(seconds):
  seconds = int(round(seconds))
  hours, rest = divmod(seconds, 3600)
  minutes, secs = divmod(rest, 60)
  if hours:
    return '%d:%02d:%02d' % (hours, minutes, secs)
  return '%d:%02d' % (minutes, secs)


def format_value(value, kind):
  if kind == TIME:
    return format_time(value)
  if kind == DISTANCE:
    return '%.2f' % (value / 1000.0)
  return '%d' % round(value)


UNITS = {TIME: '', DISTANCE: 'km', CLIMB: 'm'}


def format_pace(seconds_per_km):
  seconds = int(round(seconds_per_km))
  return '%d:%02d/km' % divmod(seconds, 60)


def stats(type_id, record):
  """A few numbers about the record and the activity it was set in:
  [(icon, text)]. Pace (running) or speed (cycling) of the record itself
  when it's a timed distance, else of the whole activity; then the
  activity's average heart rate."""
  out = []
  meters, seconds = LENGTHS.get(type_id), record.get('value')
  if not meters:
    meters, seconds = record.get('distance'), record.get('duration')
  if meters and seconds:
    if SPORT.get(type_id) == CYCLING:
      out.append(('speedometer2', '%.1f km/h' % (meters / seconds * 3.6)))
    else:
      out.append(('stopwatch', format_pace(seconds / meters * 1000)))
  if record.get('hr'):
    out.append(('heart-pulse', '%d' % round(record['hr'])))
  return out


def parse_date(text):
  try:
    return date(*[int(part) for part in (text or '').split('-')])
  except TypeError, ValueError:
    return None


def rankings(club, members, data=None):
  """One ranking per record of the club: [{key, name, kind, rows}], where
  rows are [{member, value, shown, unit, date, name}] best first.
  members are [(garmin id, member)]; anyone without a shared record is left
  out of that ranking. Ties go to whoever set it first."""
  data = load() if data is None else data
  people = data.get('people') or {}
  boards = []
  for type_id, key, name, kind in RECORDS[club]:
    rows = []
    for garmin_id, member in members:
      record = (people.get((garmin_id or '').lower()) or {}).get(str(type_id))
      if not record:
        continue
      rows.append(
        {
          'member': member,
          'value': record['value'],
          'shown': format_value(record['value'], kind),
          'unit': UNITS[kind],
          'date': parse_date(record.get('date')),
          'name': record.get('name') or '',
          'race': bool(record.get('race')),
          'stats': stats(type_id, record),
        }
      )
    better = (lambda row: row['value']) if kind == TIME else (lambda row: -row['value'])
    rows.sort(key=lambda row: (better(row), row['date'] or date.max))
    boards.append({'key': key, 'name': name, 'kind': kind, 'rows': rows})
  return boards


def total_board(members, data=None):
  """The members by total distance, shaped like a board of rankings() with a
  note on what it counts. It's the same for both clubs: Garmin shares the
  all-time total for all sports together only. Values are whole kilometres."""
  data = load() if data is None else data
  totals = data.get('totals') or {}
  rows = []
  for garmin_id, member in members:
    km = round((totals.get((garmin_id or '').lower()) or {}).get('lifetime', 0) / 1000)
    if km:
      rows.append(
        {
          'member': member,
          'value': km,
          'shown': i18n.format_number(km),
          'unit': 'km',
          'earth': i18n.format_number(km / EARTH, 1),
        }
      )
  rows.sort(key=lambda row: -row['value'])
  return {
    'key': 'total',
    'name': 'Συνολική απόσταση',
    'note': 'Όλα τα αθλήματα, από την αρχή',
    'kind': TOTAL,
    'rows': rows,
  }


def best_version(boards):
  """Changes with the best of each record, which is what the picture of the page shows
  (control/og.py), so that chat apps ask for the new one."""
  best = [board['rows'][0]['shown'] for board in boards if board['rows']]
  return '%08x-%d' % (zlib.crc32(repr(best).encode()), PICTURE)


def places(boards, member, keys):
  """Where the member stands in the boards: [{name, place, shown, unit}], only
  the records in keys, or everything they have when none of those is there."""
  found = [
    (board['key'], dict(name=board['name'], place=place, shown=row['shown'], unit=row['unit']))
    for board in boards
    for place, row in enumerate(board['rows'], 1)
    if row['member'] == member
  ]
  return [row for key, row in found if key in keys] or [row for _, row in found]


def sub_3(boards):
  """Whoever has run a marathon under three hours, as their rows of the ranking. As the page
  rounds it: what shows as 3:00:00 isn't one."""
  rows = [row for board in boards if board['key'] == 'marathon' for row in board['rows']]
  return [row for row in rows if round(row['value']) < THREE_HOURS]


def pending(members, data=None):
  """Members whose Garmin id isn't in the snapshot yet: they put it on
  their profile after the last pull."""
  data = load() if data is None else data
  people = data.get('people') or {}
  return [member for garmin_id, member in members if (garmin_id or '').lower() not in people]


def hidden(club, members, data=None):
  """Members who were pulled but have no shared record of this club: their
  records are private (or they have none yet)."""
  data = load() if data is None else data
  people = data.get('people') or {}
  types = [str(type_id) for type_id, _, _, _ in RECORDS[club]]
  return [
    member
    for garmin_id, member in members
    if (garmin_id or '').lower() in people
    and not any(t in people[(garmin_id or '').lower()] for t in types)
  ]


def missing(garmin_id, data=None):
  """What keeps this member's Garmin off the pages, for the notice only they
  see: 'pull' (added after the last pull, so we don't know yet), 'records'
  (pulled, and nothing on it is public), 'total' (the records are public, the
  total distance isn't), or '' when it's all there or they have no Garmin."""
  key = (garmin_id or '').lower()
  if not key:
    return ''
  data = load() if data is None else data
  people = data.get('people') or {}
  if key not in people:
    return 'pull'
  if not people[key]:
    return 'records'
  return '' if ((data.get('totals') or {}).get(key) or {}).get('lifetime') else 'total'


def ids(members):
  """Lower-case Garmin ids to pull records for."""
  return sorted(set((garmin_id or '').lower() for garmin_id, _ in members if garmin_id))
