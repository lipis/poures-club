"""Poures MTV (tv_guide.MTV), the channel of Poures TV with nothing but music. What there is to
say about each song is in mtv.py, which bands are on it in mtv_acts.py, and how it plays them in
site/mtv.ts.

It has one show, which never ends, and that show has one scene: all the songs, with everything
that goes around them, for the browser to play by itself. Between two songs is the sign of the
channel, made of french fries, and around the video a stage, a sofa or a turntable. Two potatoes
sit on the sofa and have an opinion.

The other show is what is on when there is nothing to play, or when whoever runs Poures TV has
taken the music off the air: the band is tuning. It looks like the test card of every channel.

Along the bottom are the dedications, as on every music channel of the nineties. They are from
vegetables to vegetables, so nobody of ours has to explain anything to anyone. Between them are the
bands, and where the ones of the Studio play next (studio.py)."""

from datetime import datetime
from datetime import UTC

import band
import gigs
import i18n
from i18n import gettext as _
import mtv
import mtv_bands
import mtv_desk
from once import once
import slam_store
import studio
import tv_desk

from . import mtv_acts
from .tv_shows import scene
from .tv_shows import show

NAME = 'mtv'  # of the show
# Its scenes. No card comes before them, as before no film, but films they are not.
KINDS = ('mtv', 'tuning')
HOUR = 60 * 60  # seconds. The show has no end, but every show says how long it is.
OLD = 2  # years, and then it is worth saying how many
PIECES = 5  # of what it says about one song, at most
FEW = 5  # titles of a band, in one line along the bottom

# What the one who presents says between two songs, and never more than one line of it.
SAYS = (
  'Μουσική τηλεόραση. Με μουσική.',
  'Χωρίς διαφημίσεις. Δεν μας πήρε κανείς.',
  'Από την αρχή; Αυτό το κάνουν οι άλλοι.',
  'Το ρεφρέν; Θα έρθει όποτε έρθει.',
  'Όποιος κοιμηθεί, γίνεται πουρές.',
  'Μη φύγεις. Δεν έχει διάλειμμα ούτε για μένα.',
  'Αυτό το ζήτησε η γειτόνισσα. Να το κλείσουμε, δηλαδή.',
  'Κάποιος να ανοίξει το παράθυρο. Να ακούσουν κι οι απέναντι.',
  'Το επόμενο είναι το αγαπημένο μου. Όπως και το προηγούμενο.',
  'Όποιος χορεύει καθιστός, μετράει κανονικά.',
  'Διάλειμμα πέντε δευτερολέπτων. Τα έκλεψα από το τραγούδι.',
)
# The two on the sofa. The first one speaks first.
SOFA = (
  ('Έφερες πατατάκια;', 'Είναι συγγενείς.'),
  ('Χαμήλωσέ το λίγο.', 'Όχι.'),
  ('Μπορώ να το παίξω κι εγώ αυτό.', 'Δεν έχεις χέρια.'),
  ('Rock;', 'Εγώ κάνω μόνο το roll.'),
  ('Αυτό το ξέρω!', 'Το λες σε όλα.'),
  ('Πότε έχει διαφημίσεις;', 'Ποτέ.', 'Και πότε πάμε τουαλέτα;'),
  ('Από πότε καθόμαστε εδώ;', 'Από τη συγκομιδή.'),
  ('Συγκινήθηκα.', 'Κι εγώ. Μπορεί να είναι και το κρεμμύδι.'),
  ('Όταν μεγαλώσω, θα γίνω ντράμερ.', 'Θα γίνεις πουρές.'),
  ('Ωραίο το σόλο.', 'Αυτό ήταν το ψυγείο.'),
)
# From whom, to whom: it runs along the bottom.
DEDICATIONS = (
  'Στη Spunta, από έναν θαυμαστή στο ίδιο τσουβάλι',
  'Στον φούρνο, με αγάπη. Μην ξανάρθεις',
  'Σε όλα τα πατατάκια που έφυγαν νωρίς',
  'Στο κρεμμύδι, που μας κάνει πάντα να κλαίμε',
  'Στο ψυγείο, για το μπάσο',
  'Στη γλυκοπατάτα, από όλο το ράφι',
)


def told(value):
  return band.told(value, i18n.get_lang())


def about(one, year, act):
  """What it says about a song while it is on: [[the text, who says so]]."""
  song, record = one.song, one.record
  clock = band.clock(song['s'])
  found = [[told(song['note']), '']] if song['note'] else []
  found += [[told(story['text']), story['source']] for story in one.stories]
  is_alone = act.is_whole and mtv.is_single(record)
  if is_alone and record['year']:
    found.append([_('Βγήκε μόνο του, χωρίς δίσκο.'), ''])
  elif act.is_whole and not is_alone and song['title'] == record['title']:
    found.append([_('Αυτό έδωσε το όνομά του στον δίσκο.'), ''])
  if one.is_longest:
    found.append([_('Το πιο μεγάλο τραγούδι τους: {clock}.', clock=clock), ''])
  elif one.is_shortest:
    found.append([_('Το πιο μικρό τραγούδι τους: {clock}.', clock=clock), ''])
  else:
    found.append([_('Ολόκληρο κρατάει {clock}.', clock=clock), ''])
  if one.number and not mtv.is_single(record):
    count = len(record['songs'])
    found.append([_('Νούμερο {n} στον δίσκο, από τα {count}.', n=one.number, count=count), ''])
  years = year - record['year']
  if record['year'] and years >= OLD:
    found.append([_('Βγήκε το {year}, πριν από {n} χρόνια.', year=record['year'], n=years), ''])
  return found[:PIECES]


def key_of(act, song):
  """What the order of the songs knows it by (site/mtv-order.ts)."""
  return song['id'] if act.ref == mtv_bands.FIRST else '%s-%s' % (act.ref, song['id'])


def band_of(act):
  """What the browser has to know of a band."""
  row, name = act.row, act.file['band']
  stories = [[told(one['text']), one['source']] for one in mtv.of_the_band(act.file)]
  return {
    'name': name,
    # What they say of themselves has their name under it.
    'stories': [[line, name] for line in row.facts] + stories,
    'look': row.look,
    'line': row.line,
    'url': row.url,
    'often': row.often,
  }


def song_of(act, one, band, year):
  """And of a song. sound: its MP3, and then the picture with it is ours (site/mtv-clip.ts)."""
  song, record = one.song, one.record
  is_alone = mtv.is_single(record) and (act.is_whole or record['title'] == song['title'])
  found = {
    'key': key_of(act, song),
    's': song['s'],
    'video': song['video'],
    'title': song['title'],
    'band': band,
    'record': '' if is_alone else record['title'],
    'year': record['year'],
    'about': about(one, year, act),
  }
  if song['sound']:
    found |= {'sound': song['sound'], 'cover': record['picture']}
  return found


def air_of(acts, premiere=None):
  """Everything that the browser plays, or None without a song."""
  year = slam_store.today().year
  songs = [
    song_of(act, one, n, year)
    for n, act in enumerate(acts)
    for one in mtv.songs(act.file, act.is_whole)
  ]
  if not songs:
    return None
  found = {
    'bands': [band_of(act) for act in acts],
    'songs': songs,
    'says': [_(line) for line in SAYS],
    'sofa': [[_(line) for line in lines] for lines in SOFA],
    'midnight': _('Η πατάτα των μεσανύχτων'),
  }
  return found | ({'premiere': premiere} if premiere else {})


@once
def premiere():
  """The song that everybody hears together, while it is ahead and until it is over: (the Act, the
  song, when it begins, in UTC), or None."""
  found = mtv_desk.premiere()
  act = next((one for one in mtv_acts.acts() if found and one.ref == found['band']), None)
  songs = [song for record in act.file['records'] for song in record['songs']] if act else []
  song = next((one for one in songs if one['id'] == found['song']), None)
  return (act, song, datetime.fromisoformat(found['at'])) if song else None


@once
def air():
  found = premiere()
  if found:
    act, song, at = found
    ms = int(at.replace(tzinfo=UTC).timestamp() * 1000)
    found = {'key': key_of(act, song), 'at': ms}
  return air_of(mtv_acts.acts(), found)


@show(NAME, 'Μουσική χωρίς διάλειμμα', 'MTV', 'music-note-beamed', is_film=True)
def non_stop(_viewer):
  """It begins at once, with no card before it, as films do."""
  if air():
    yield scene('mtv', HOUR, air=air())


@show('tuning', 'Κουρδίζουμε', 'PLEASE STAND BY', 'vinyl-fill', is_film=True)
def no_music(_viewer):
  """No channel is ever empty."""
  if not (air() and tv_desk.is_on(tv_desk.SHOW, NAME)):
    line = _('Η μπάντα κουρδίζει. Η μουσική έρχεται.')
    yield scene('tuning', 60, line=line, wait=line)


def along_the_bottom():
  """What runs along the bottom of the channel: [(what it is about, the line)]."""
  lines, today = [], slam_store.today()
  for act in mtv_acts.acts():
    date = studio.next_date(act.row.dates, today) if studio.is_out(act.row) else None
    if date:
      day = i18n.format_date(gigs.day_of(date), 'weekday')
      lines.append((act.file['band'], '%s, %s' % (day, date['where'])))
    records = act.file['records']
    count = sum(len(record['songs']) for record in records)
    if act.is_whole and count > 1:
      lines.append((act.file['band'], _('{n} τραγούδια', n=count)))
      lines += [(str(record['year']), record['title']) for record in records]
    else:
      titles = [record['title'] for record in records]
      lines.append((act.file['band'], ', '.join(titles[:FEW])))
  dedications = [(_('Αφιέρωση'), _(line)) for line in DEDICATIONS]
  # One of theirs after each of ours.
  mixed = []
  for n in range(max(len(lines), len(dedications))):
    mixed += [*lines[n : n + 1], *dedications[n : n + 1]]
  return mixed
