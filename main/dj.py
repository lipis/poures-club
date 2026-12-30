"""A DJ. A hidden page (control/dj.py): a wall of lamps, somebody at the decks who doesn't say
a word, and a crowd that whoever is looking holds back and lets go (site/dj.ts). Under it,
their sets, the nights that they play next, and a box for requests that is there for fun: the
lamps have an answer for everybody, and nothing of it leaves the browser.

Nothing comes in a file. Whoever the page is about, and whoever made it, put everything on it
from the desk at its end: the name and the flag on the booth, links to the sets, nights, and
photos from Google Photos.

A set is a link (dj_sets.py), because the songs in it are of other people. Mixcloud,
SoundCloud and YouTube have their permission, and we don't: the site only takes music from
whoever made it (tracks.py). Their player comes on the page once somebody taps the record.

A photo is never shown as one. The lamps behind the decks light up with it, so all that the
site keeps of it is a dot for every lamp, without its colours (photo.dots()): enough to see
that it was a good night, and too little to see who was there.

A night isn't over at midnight, that is when it begins: it is on the page until MORNING.

What they say about themselves is on a sheet of paper, mostly under black tape, as DJs used to
cover the labels of their records so that nobody could see what was playing. A good drop shakes
one piece off. The words under it aren't on the page before that, so no search engine reads
them, and a piece with nothing under it never comes off.

Here are the rules, with plain values in and out. One model.RunLog has all of it, the words,
the links and the days, and a model.RunPicture each photo."""

import datetime
import re
import uuid

import dj_sets
import flags
import gigs

NAME = 24  # letters, as many as go on the booth
# On the booth until they pick another one. The sun is up when these nights end.
FLAG = 'br'
FLAGS = {flags.OURS, *(key for key, _name in flags.WORLD)}
SETS = 60  # at once
NIGHTS = 20
PHOTOS = 12
DOTS = 160  # on the long side of a photo: a wall on a big screen has about so many lamps
BIO = 12  # lines on the paper
LINE = 280  # letters of each
MORNING = datetime.timedelta(hours=8)
EMPTY = {'name': '', 'flag': FLAG, 'sets': [], 'nights': [], 'photos': [], 'bio': []}
# What can be taken off the page, and put back for gigs.BACK.
ROWS = ('sets', 'nights', 'photos')

# What the lamps answer to a request, in Greek for gettext(). It is loud up there, so they come
# in this order at first. Then they are dealt like cards: none comes again before all of them
# have.
ANSWERS = (
  'Τι;',
  'Πιο δυνατά',
  'Δεν ακούω',
  'Όχι',
  'Το έχω στο άλλο στικάκι',
  'Παίζει μετά',
  'Έχεις γενέθλια;',
  'Το έπαιξα πριν έρθεις',
  'Ωραίο. Σε άλλο party',
)


def tonight(now):
  """The day that it is on the dance floor, by the clock in Greece: at five in the morning it
  is still yesterday's."""
  return (now - MORNING).date()


def there(rows):
  return [one for one in rows if not one.get('gone')]


###############################################################################
# What goes on the page
###############################################################################
def named(data, values):
  """The name and the flag of the booth, from what was typed. Without a name it is the one
  that they have on the site."""
  flag = values.get('flag')
  return data | {
    'name': gigs.one_line(values.get('name'), NAME),
    'flag': flag if flag in FLAGS else data['flag'],
  }


def with_set(data, one):
  """With a new set (dj_sets.from_link()) first, or gigs.Wrong. The same one twice is the one
  that was there, back on top."""
  sets = [other for other in data['sets'] if other['url'] != one['url']]
  if len(there(sets)) >= SETS:
    raise gigs.Wrong('Η θήκη γέμισε. Βγάλε πρώτα έναν δίσκο.')
  return data | {'sets': [one, *sets]}


def called(data, id, title):
  """With another title on the sleeve of a set."""
  title = gigs.one_line(title, dj_sets.TITLE)
  return data | {
    'sets': [one | {'title': title} if title and one['id'] == id else one for one in data['sets']]
  }


def night(values, today):
  """A new night from what was typed, {id, where, day, url}, or gigs.Wrong."""
  where = gigs.one_line(values.get('where'), gigs.WHERE)
  if not where:
    raise gigs.Wrong('Γράψε και πού παίζεις.')
  try:
    day = datetime.date.fromisoformat(values.get('day') or '')
  except ValueError:
    raise gigs.Wrong('Γράψε και ποια μέρα.') from None
  if day < today:
    raise gigs.Wrong('Αυτή η νύχτα πέρασε. Μακάρι να ξαναγινόταν.')
  return {
    'id': uuid.uuid4().hex[:8],
    'where': where,
    'day': day.isoformat(),
    'url': gigs.link(values.get('url')),
  }


def with_night(data, one):
  if len(there(data['nights'])) >= NIGHTS:
    raise gigs.Wrong('Έχεις ήδη πολλές νύχτες. Βγάλε πρώτα μία.')
  return data | {'nights': [*data['nights'], one]}


def with_photo(data, one):
  return data | {'photos': [*data['photos'], one]}


def with_bio(data, text):
  """With what was typed on the paper, a line for each thing."""
  lines = [gigs.one_line(line, LINE) for line in (text or '').splitlines()]
  return data | {'bio': [line for line in lines if line][:BIO]}


def taped(line):
  """(what anybody reads, what is under the tape) of a line of the paper. The tape begins after
  a colon, and with nothing written there it is ''. Without a colon there is no tape: None."""
  found = re.fullmatch(r'(.+?):(?: (.+))?', line)
  return (found[1], found[2] or '') if found else (line, None)


def coming(nights, today):
  """The nights that aren't over, the next one first, each with the days that are left."""
  found = [one | {'left': (gigs.day_of(one) - today).days} for one in there(nights)]
  return sorted((one for one in found if one['left'] >= 0), key=lambda one: one['day'])


###############################################################################
# What comes off it
###############################################################################
def taken_down(data, what, id, now):
  return data | {what: gigs.taken_down(data[what], id, now)}


def put_back(data, what, id):
  return data | {what: gigs.put_back(data[what], id)}


def swept(data, today, now):
  """Without what nobody can put back any more, and the nights that are over."""
  since = (now - gigs.BACK).isoformat()
  kept = {what: [one for one in data[what] if one.get('gone', since) >= since] for what in ROWS}
  return data | kept | {'nights': [one for one in kept['nights'] if gigs.day_of(one) >= today]}
