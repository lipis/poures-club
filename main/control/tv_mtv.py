"""Poures MTV (tv_guide.MTV), the channel of Poures TV with nothing but music. What there is to
say about each song is in mtv.py, and how it plays them in site/mtv.ts.

It has one show, which never ends, and that show has one scene: all the songs, with everything
that goes around them, for the browser to play by itself. Between two songs is the sign of the
channel, made of french fries, and around the video a stage, a sofa or a turntable. Two potatoes
sit on the sofa and have an opinion.

The other show is what is on when there is nothing to play, or when whoever runs Poures TV has
taken the music off the air: the band is tuning. It looks like the test card of every channel.

Along the bottom are the dedications, as on every music channel of the nineties. They are from
vegetables to vegetables, so nobody of ours has to explain anything to anyone."""

import band
import i18n
from i18n import gettext as _
import mtv
from once import once
import slam_store
import tv_desk

from .band import saved
from .tv_shows import scene
from .tv_shows import show

NAME = 'mtv'  # of the show
# Its scenes. No card comes before them, as before no film, but films they are not.
KINDS = ('mtv', 'tuning')
HOUR = 60 * 60  # seconds. The show has no end, but every show says how long it is.
OLD = 2  # years, and then it is worth saying how many
PIECES = 5  # of what it says about one song, at most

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


@once
def bands():
  """The files of the bands that are on the channel. A song here is a video."""
  return [file for file in [saved()] if file]


def told(value):
  return band.told(value, i18n.get_lang())


def about(one, year):
  """What it says about a song while it is on: [[the text, who says so]]."""
  song, record = one.song, one.record
  found = [[told(song['note']), '']] if song['note'] else []
  found += [[told(story['text']), story['source']] for story in one.stories]
  if mtv.is_single(record):
    found.append([_('Βγήκε μόνο του, χωρίς δίσκο.'), ''])
  elif song['title'] == record['title']:
    found.append([_('Αυτό έδωσε το όνομά του στον δίσκο.'), ''])
  if one.is_longest:
    found.append([_('Το πιο μεγάλο τραγούδι τους: {clock}.', clock=band.clock(song['s'])), ''])
  elif one.is_shortest:
    found.append([_('Το πιο μικρό τραγούδι τους: {clock}.', clock=band.clock(song['s'])), ''])
  else:
    found.append([_('Ολόκληρο κρατάει {clock}.', clock=band.clock(song['s'])), ''])
  if not mtv.is_single(record):
    count = len(record['songs'])
    found.append([_('Νούμερο {n} στον δίσκο, από τα {count}.', n=one.number, count=count), ''])
  years = year - record['year']
  if years >= OLD:
    found.append([_('Βγήκε το {year}, πριν από {n} χρόνια.', year=record['year'], n=years), ''])
  return found[:PIECES]


@once
def air():
  """Everything that the browser plays, or None without a song."""
  year, found, songs = slam_store.today().year, [], []
  for file in bands():
    found.append(
      {
        'name': file['band'],
        'stories': [[told(one['text']), one['source']] for one in mtv.of_the_band(file)],
      }
    )
    songs += [
      {
        'key': one.song['video'],
        's': one.song['s'],
        'video': one.song['video'],
        'title': one.song['title'],
        'band': len(found) - 1,
        'record': '' if mtv.is_single(one.record) else one.record['title'],
        'year': one.record['year'],
        'about': about(one, year),
      }
      for one in mtv.songs(file)
    ]
  if not songs:
    return None
  return {
    'bands': found,
    'songs': songs,
    'says': [_(line) for line in SAYS],
    'sofa': [[_(line) for line in lines] for lines in SOFA],
    'midnight': _('Η πατάτα των μεσανύχτων'),
  }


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
  lines = []
  for file in bands():
    count = sum(len(record['songs']) for record in file['records'])
    if count > 1:
      lines.append((file['band'], _('{n} τραγούδια', n=count)))
    lines += [(str(record['year']), record['title']) for record in file['records']]
  dedications = [(_('Αφιέρωση'), _(line)) for line in DEDICATIONS]
  # One of theirs after each of ours.
  mixed = []
  for n in range(max(len(lines), len(dedications))):
    mixed += [*lines[n : n + 1], *dedications[n : n + 1]]
  return mixed
