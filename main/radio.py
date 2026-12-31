"""A DJ with a radio. A personal page (control/radio.py) that is one: every set of theirs is a
station on the dial, whoever is looking switches it on and looks for them with the knob, and the
one that they find goes on playing while they walk around the site (site/dj-player.ts). Between
two stations there is noise, and somebody who isn't on the dial (site/radio-air.ts).

Nobody has to fill it in: until there are sets it plays by itself, and answers the questions of
the interview too. What it plays are SONGS, and one of them leaves for every set that comes.

Everything else on it comes from the desk at its end, as on the page of the other one (dj.py),
whose rules for sets, nights and photos hold here too. Or it comes in a file, for whoever would
rather say it out loud and have it written down: what is in a file is added to what is there.

A station keeps its frequency for good, so that people remember it: free() gives a new one that
of the song that leaves, and after them the middle of the widest silence. One that is taken off
has it for as long as it can be put back.

The holes of the speaker are a picture: the last photo that somebody has put there, or the one
that they have on the site. All that is kept of it is a dot for each hole (photo.dots()).

Here are the rules, with plain values in and out. One model.RunLog has all of it, and a
model.RunPicture each photo."""

import collections
import re

import dj
import gigs

# The dial, in tenths: 942 is 94.2.
LOW, HIGH = 880, 1080
# What the radio plays by itself, in the order in which they leave: only what has turned a
# hundred, so that it belongs to everybody. The remixes are ours (site/radio-songs.ts, by the
# same names). at: on the dial. by: whose, and when. now: what we made of it. says: the glass,
# to whoever finds it.
Song = collections.namedtuple('Song', 'at title by now says')
SONGS = {
  'grieg': Song(
    1024,
    'Στο παλάτι του βασιλιά του βουνού',
    'Έντβαρντ Γκριγκ, 1875',
    'techno',
    'Αρχίζει ήσυχα',
  ),
  'bizet': Song(
    933, 'Χαμπανέρα, από την Κάρμεν', 'Ζωρζ Μπιζέ, 1875', 'reggaeton', 'Το reggaeton του 1875'
  ),
  'bach': Song(
    1066,
    'Τοκάτα και φούγκα σε ρε ελάσσονα',
    'Γιόχαν Σεμπάστιαν Μπαχ, 18ος αιώνας',
    'acid',
    'Η εκκλησία κλείνει αργά',
  ),
  'satie': Song(888, 'Γυμνοπαιδία αρ. 1', 'Ερίκ Σατί, 1888', 'chill-out', 'Για μετά το πάρτι'),
  'seikilos': Song(980, 'Επιτάφιος του Σείκιλου', 'σχεδόν 2.000 ετών', 'house', 'Όσο ζεις, λάμπε'),
}
CLOSE = 10  # nearer than this to a set, a song has left
# What it says for itself, until they do.
ANSWERS = (
  (
    'Τι παίζεις;',
    'Ό,τι έχει κλείσει τα εκατό. Έτσι δεν μπορεί να πει κανείς ότι το άκουσε πρώτος.',
  ),
  ('Παίρνεις παραγγελίες;', 'Φέρε μου κάτι άνω των εκατό και το συζητάμε.'),
  ('Κι αν δεν χορεύει κανείς;', 'Δεν έχω μάτια. Στο μυαλό μου χορεύουν όλοι.'),
  ('Αγαπημένος δίσκος;', 'Του Σείκιλου. Βγήκε σε μάρμαρο και δεν κόλλησε ποτέ.'),
  (
    'Κι όταν έρθει ο DJ;',
    'Του δίνω τους σταθμούς έναν έναν. Σε εκατό χρόνια θα παίζω κι αυτόν.',
  ),
)
MUSIC = 6  # kinds of it, on the front of the radio
KIND = 16  # letters of each
TOP = 5  # records that they would never sell
RECORD = 80  # letters of each
TALK = 10  # questions of the interview
LINE = 280  # letters of a question and what they said
TITLE = 176  # pixels of the dial for the title of a station
DOTS = 96  # on the long side of a photo: more than a speaker has holes
EMPTY = {'name': '', 'music': [], 'sets': [], 'nights': [], 'photos': [], 'top': [], 'talk': []}
# With the question mark that Greek has, and the one of everybody else.
QUESTION = re.compile(r'(.+?[;?\u037e])\s+(.+)')


###############################################################################
# The dial
###############################################################################
def shown(at):
  """94.2, as it is on the glass."""
  return '%d.%d' % divmod(at, 10)


def is_quiet(at, taken):
  """Whether nobody of these is close to it on the dial."""
  return all(abs(at - other) >= CLOSE for other in taken)


def songs(sets):
  """[(its name, Song)] of what the radio still plays by itself next to these sets, in the
  order of the dial."""
  taken = [one['at'] for one in sets]
  still = [(name, song) for name, song in SONGS.items() if is_quiet(song.at, taken)]
  return sorted(still, key=lambda row: row[1].at)


def wide(found):
  """(pixels of the dial for each whole number of it, pixels of a title), for stations at these
  places: enough for a title between any two, and a thumb never has to go on for too long."""
  found = sorted(found)
  close = min([high - low for low, high in zip(found, found[1:])], default=HIGH - LOW)
  mhz = min(max(round(TITLE * 10 / close), 64), 1700)
  return mhz, mhz * close // 10 - 12


def free(taken, chance):
  """The frequency of a new station: the one of the next song that leaves, or else about the
  middle of the widest gap between the others. chance: from 0 to 1, so that it isn't always the
  same."""
  for song in SONGS.values():
    if is_quiet(song.at, taken):
      return song.at
  edges = [LOW, *sorted(taken), HIGH]
  wide, low = max((high - low, low) for low, high in zip(edges, edges[1:]))
  return low + max(round(wide * (0.4 + 0.2 * chance)), 1)


def with_set(data, one, chance):
  """With a new set (dj_sets.from_link()) first, or gigs.Wrong. One that was there already is
  where everybody has found it before."""
  same = [other['at'] for other in data['sets'] if other['url'] == one['url']]
  taken = [other['at'] for other in data['sets'] if other['url'] != one['url']]
  return dj.with_set(data, one | {'at': same[0] if same else free(taken, chance)})


###############################################################################
# What they say
###############################################################################
def named(data, values):
  """The name on the wall, and the music on the radio: 'Funk, disco, whatever'."""
  music = [gigs.one_line(one, KIND) for one in re.split(r'[,\n]', values.get('music') or '')]
  return data | {
    'name': gigs.one_line(values.get('name'), dj.NAME),
    'music': [*dict.fromkeys(one for one in music if one)][:MUSIC],
  }


def few(music):
  """The kinds of music that have room next to each other on a card, one or two, or what every
  radio plays."""
  return (music[:2] if len(''.join(music[:2])) < KIND else music[:1]) or ['FM']


def lines(text, most, long):
  """What was typed, a line for each thing."""
  found = [gigs.one_line(line, long) for line in (text or '').splitlines()]
  return [line for line in found if line][:most]


def with_top(data, text):
  return data | {'top': lines(text, TOP, RECORD)}


def with_talk(data, text):
  return data | {'talk': lines(text, TALK, LINE)}


def with_photo(data, one, now):
  """With another photo in the speaker. For an hour they can have the one before it back."""
  before = [
    other if other.get('gone') else other | {'gone': now.isoformat()} for other in data['photos']
  ]
  return data | {'photos': [*before, one]}


def countdown(top):
  """[(its place, whose, what)], the first one last as on every radio. Without a dash there is
  nobody's name: 'Somebody - Something'."""
  found = []
  for place, line in enumerate(top, 1):
    whose, dash, what = re.sub(r'\s+[-–—]\s+', '\0', line, count=1).partition('\0')
    found.append((place, whose if dash else '', what if dash else whose))
  return found[::-1]


def asked(line):
  """(what the potato asks, what they say). '' for what they say on their own."""
  found = QUESTION.fullmatch(line)
  return (found[1], found[2]) if found else ('', line)


###############################################################################
# In a file
###############################################################################
LISTS = ('music', 'sets', 'nights', 'top', 'talk')


def name_in(file):
  """The whole name of whoever a file is about, or a ValueError for a file of something else:
  {name, called, music, sets, nights, top, talk}, with whatever it has to say of these. `sets`
  are links, and `called` is what goes on the wall."""
  name = gigs.one_line(str(file.get('name') or ''), 80)
  if not name or not set(file) <= {'name', 'called', *LISTS}:
    raise ValueError('Not a file of a radio')
  if not all(isinstance(file.get(key, []), list) for key in LISTS):
    raise ValueError('A list is missing')
  return name


def with_file(data, file, sets, today, chance):
  """With what is in a file. sets: what dj_sets.from_link() has made of its links. What the
  page has of these and the file doesn't say stays: whoever is at the desk may have put it
  there since."""
  text = lambda key: '\n'.join(str(one) for one in file.get(key, data[key]))
  data = named(data, {'name': file.get('called', data['name']), 'music': text('music')})
  data = with_talk(with_top(data, text('top')), text('talk'))
  known = {(one['where'], one['day']) for one in dj.there(data['nights'])}
  for one in [dj.night(values, today) for values in file.get('nights', [])]:
    if (one['where'], one['day']) not in known:
      data = dj.with_night(data, one)
  # The first one of the file is on top.
  for one in reversed(sets):
    data = with_set(data, one, chance)
  return data
