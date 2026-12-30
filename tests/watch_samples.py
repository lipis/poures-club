"""Made-up files of the kind members bring: the export of the Health app of an
iPhone and the download of Strava, with the files of the watches in it. All in the
middle of the sea."""

import csv
import gzip
import io
import math
import struct
import zipfile
from datetime import UTC
from datetime import datetime
from datetime import timedelta
from datetime import timezone
from itertools import zip_longest

SEA = (36.5, 18.5)
RUN = 'HKWorkoutActivityTypeRunning'
RIDE = 'HKWorkoutActivityTypeCycling'
WALK = 'HKWorkoutActivityTypeWalking'
HIKE = 'HKWorkoutActivityTypeHiking'
WATCH = 'Apple\u00a0Watch της Δοκιμής'
# As the iPhone writes it, with a > that no XML should have there.
DEVICE = (
  '&lt;&lt;HKDevice: 0x30&gt;, name:Apple Watch, manufacturer:Apple Inc., '
  'model:Watch, hardware:Watch7,2, software:11.6.1>'
)


def athens(*moment):
  return datetime(*moment, tzinfo=timezone(timedelta(hours=2)))


def steps(start, paces, metres=10.0):
  """Moments and metres so far: metres after metres, each at a pace of so many
  seconds a kilometre."""
  points = [(start, 0.0)]
  for pace in paces:
    when, far = points[-1]
    points.append((when + timedelta(seconds=pace * metres / 1000), far + metres))
  return points


def zipped(files, comment=b''):
  out = io.BytesIO()
  with zipfile.ZipFile(out, 'w', zipfile.ZIP_DEFLATED) as pack:
    pack.comment = comment
    for name, data in files.items():
      pack.writestr(name, data)
  return out.getvalue()


###############################################################################
# The Health app
###############################################################################
def stamp(when):
  return when.strftime('%Y-%m-%d %H:%M:%S %z')


def records(points, kind='WalkingRunning', source=WATCH, unit='km'):
  """The metres of a watch, from each moment to the next. Its clock knows whole
  seconds only."""
  per = {'km': 1000, 'mi': 1609.344}[unit]
  return ''.join(
    f' <Record type="HKQuantityTypeIdentifierDistance{kind}" sourceName="{source}"'
    f' sourceVersion="11.6.1" device="{DEVICE}" unit="{unit}" creationDate="{stamp(end)}"'
    f' startDate="{stamp(start)}" endDate="{stamp(end)}" value="{(far - near) / per:.7g}"/>\n'
    for (start, near), (end, far) in zip(points, points[1:])
  )


def workout(
  start, end, km, kind=RUN, source=WATCH, device=DEVICE, about=None, inside='', old=False
):
  """A workout, with its metres where iPhones write them since 2022, or where the
  old ones did."""
  about = {'HKIndoorWorkout': '0', 'HKTimeZone': 'Europe/Athens'} | (about or {})
  what = 'Cycling' if kind == RIDE else 'WalkingRunning'
  minutes = (end - start).total_seconds() / 60
  total = f' totalDistance="{km}" totalDistanceUnit="km"' if old else ''
  parts = ''.join(
    f'  <MetadataEntry key="{key}" value="{value}"/>\n' for key, value in about.items()
  )
  if not old:
    # Twice the same attribute: some iPhones did that.
    parts += (
      f'  <WorkoutStatistics type="HKQuantityTypeIdentifierDistance{what}"'
      f' startDate="{stamp(start)}" startDate="{stamp(start)}" endDate="{stamp(end)}"'
      f' sum="{km}" unit="km"/>\n'
    )
  return (
    f' <Workout workoutActivityType="{kind}" duration="{minutes}" durationUnit="min"{total}'
    f' sourceName="{source}" sourceVersion="11.6.1" device="{device}" creationDate="{stamp(end)}"'
    f' startDate="{stamp(start)}" endDate="{stamp(end)}">\n{parts}{inside}'
    ' </Workout>\n'
  )


def on_route(name):
  """Where a workout says that its route is."""
  return (
    f'  <WorkoutRoute sourceName="{WATCH}"><MetadataEntry key="HKIndoorWorkout" value="1"/>'
    f'<FileReference path="/workout-routes/{name}"/></WorkoutRoute>\n'
  )


def health(*parts, name='export.xml', files=None):
  """The zip of the Health app, with what else is always in it."""
  xml = (
    '<?xml version="1.0" encoding="UTF-8"?>\n<!DOCTYPE HealthData [\n'
    '<!ELEMENT HealthData (ExportDate,Me,(Record|Workout)*)>\n]>\n'
    '<HealthData locale="el_GR">\n <ExportDate value="2026-12-26 10:00:00 +0200"/>\n'
    ' <Record type="HKQuantityTypeIdentifierHeartRate" sourceName="Heart" unit="count/min"'
    ' startDate="2026-01-01 10:00:00 +0200" endDate="2026-01-01 10:00:00 +0200" value="61"/>\n'
    f'{"".join(parts)}</HealthData>\n'
  )
  return zipped(
    {
      'apple_health_export/export_cda.xml': '<ClinicalDocument>' + ' ' * len(xml.encode()) * 2,
      f'apple_health_export/{name}': xml,
      'apple_health_export/electrocardiograms/ecg_2026-01-01.csv': 'Name,Somebody\n',
    }
    | {f'apple_health_export/workout-routes/{path}': data for path, data in (files or {}).items()}
  )


###############################################################################
# The files of the watches
###############################################################################
def spots(points):
  """Where they were at each moment: due north, over the sea."""
  metre = 180 / math.pi / 6371000
  return [(when, SEA[0] + far * metre, SEA[1]) for when, far in points]


def utc(when):
  return when.astimezone(UTC).strftime('%Y-%m-%dT%H:%M:%SZ')


def gpx(points, kind='running', heights=()):
  """heights: metres over the sea of the first ones, and the rest are on the beach."""
  line = ''.join(
    f'<trkpt lat="{lat:.7f}" lon="{lon:.7f}"><ele>{high}</ele><time>{utc(when)}</time></trkpt>\n'
    for (when, lat, lon), high in zip_longest(spots(points), heights, fillvalue=3.0)
  )
  return (
    '<?xml version="1.0" encoding="UTF-8"?>\n<gpx creator="StravaGPX" version="1.1">\n'
    f'<trk><name>Never read</name><type>{kind}</type><trkseg>\n{line}</trkseg></trk></gpx>'
  )


def tcx(points, sport='Running'):
  line = ''.join(
    f'<Trackpoint><Time>{utc(when)}</Time><DistanceMeters>{far}</DistanceMeters></Trackpoint>\n'
    for when, far in points
  )
  return (
    '<?xml version="1.0" encoding="UTF-8"?>\n<TrainingCenterDatabase><Activities>'
    f'<Activity Sport="{sport}"><Id>{utc(points[0][0])}</Id><Lap><Track>{line}</Track></Lap>'
    '</Activity></Activities></TrainingCenterDatabase>'
  )


def fit(points, sport=1, sub=0, ahead=7200, metres=True, order='<', short=False):
  """The file of a watch, packed as its own bytes. order is which end of a number
  comes first, short gives each moment only its last bits."""
  epoch = 631065600
  body = b''

  def define(local, message, fields, extra=b''):
    head = 0x40 | local | (0x20 if extra else 0)
    row = b''.join(struct.pack('BBB', *field) for field in fields)
    more = struct.pack('B', len(extra) // 3) + extra if extra else b''
    number = struct.pack(order + 'H', message)
    return struct.pack('BBB', head, 0, order == '>') + number + bytes([len(fields)]) + row + more

  body += define(0, 0, [(0, 1, 0), (1, 2, 0x84)]) + struct.pack(order + 'BBH', 0, 4, 1)
  # A field of an app of the watch comes with every moment: two bytes to jump over.
  place = [(0, 4, 0x85), (1, 4, 0x85)]
  far_field = [(5, 4, 0x86)] if metres else []
  time_field = [] if short else [(253, 4, 0x86)]
  body += define(1, 20, time_field + place + far_field + [(3, 1, 2)], bytes([0, 2, 0]))
  first = round(points[0][0].timestamp()) - epoch
  if short:
    # Something has to say the whole time once.
    body += define(2, 21, [(253, 4, 0x86)]) + struct.pack(order + 'BI', 2, first)
  half = 2**31 / 180
  for (when, far), (_, lat, lon) in zip(points, spots(points)):
    now = round(when.timestamp()) - epoch
    head = (
      struct.pack('B', 0x80 | 1 << 5 | now & 0x1F) if short else struct.pack(order + 'BI', 1, now)
    )
    body += head + struct.pack(order + 'ii', round(lat * half), round(lon * half))
    if metres:
      body += struct.pack(order + 'I', round(far * 100))
    body += struct.pack('B', 150) + b'xx'
  last = round(points[-1][0].timestamp()) - epoch
  body += define(3, 18, [(253, 4, 0x86), (5, 1, 0), (6, 1, 0)])
  body += struct.pack(order + 'BIBB', 3, last, sport, sub)
  body += define(4, 34, [(253, 4, 0x86), (5, 4, 0x86)])
  body += struct.pack(order + 'BII', 4, last, last + ahead)
  return struct.pack('<BBHI4sH', 14, 32, 2132, len(body), b'.FIT', 0) + body + b'\0\0'


###############################################################################
# Strava
###############################################################################
def activity(when, kind, metres, seconds, elapsed=None, up=0, file='', shown='', number=1, top=''):
  """A row of activities.csv, as wide as the real ones up to the highest point."""
  private = 'Never "read",\nnot even this'
  return [
    number, when, private, kind, private, elapsed or seconds, shown or f'{metres / 1000:.2f}',
    171, 40, 'false', '', 'Old shoes', file, 70, '', elapsed or seconds, seconds, metres,
    5.1, 3.2, up, up, 2.5, top,
  ]  # fmt: skip


HEADS = {
  'en': [
    'Activity ID', 'Activity Date', 'Activity Name', 'Activity Type', 'Activity Description',
    'Elapsed Time', 'Distance', 'Max Heart Rate', 'Relative Effort', 'Commute',
    'Activity Private Note', 'Activity Gear', 'Filename', 'Athlete Weight', 'Bike Weight',
    'Elapsed Time', 'Moving Time', 'Distance', 'Max Speed', 'Average Speed', 'Elevation Gain',
    'Elevation Loss', 'Elevation Low', 'Elevation High',
  ],
  'de': [
    'Aktivitäts-ID', 'Aktivitätsdatum', 'Name der Aktivität', 'Aktivitätsart',
    'Aktivitätsbeschreibung', 'Verstrichene Zeit', 'Distanz', 'Max. Herzfrequenz',
    'Relativer Aufwand', 'Pendeln', 'Private Notiz', 'Ausrüstung für die Aktivität', 'Dateiname',
    'Athletengewicht', 'Fahrradgewicht', 'Verstrichene Zeit', 'Bewegungszeit', 'Distanz',
    'Höchstgeschwindigkeit', 'Durchschnittsgeschwindigkeit', 'Positive Höhenmeter',
    'Negative Höhenmeter', 'Niedrigster Punkt', 'Höchster Punkt',
  ],
}  # fmt: skip


def strava(rows, files=None, heads='en', top='', comment=b''):
  """The zip of Strava: its list, and the files of the activities."""
  out = io.StringIO()
  csv.writer(out, lineterminator='\n').writerows([HEADS[heads], *rows])
  return zipped(
    {
      f'{top}profile.csv': 'Athlete ID,First Name\n1,Somebody\n',
      f'{top}activities.csv': out.getvalue(),
      f'{top}media/photo.jpg': b'\xff\xd8',
    }
    | {
      top + name: gzip.compress(data if isinstance(data, bytes) else data.encode())
      if name.endswith('.gz')
      else data
      for name, data in (files or {}).items()
    },
    comment,
  )
