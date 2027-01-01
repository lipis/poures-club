"""The songs of the band of gigs.py on Poures TV, as MP3s that it has put there itself.

Music is of whoever made it. An MP3 that comes into the room stays in the room until the
music director says yes to that one song, and nobody can say it in their place, not even
whoever put it there. From then on the channel has PART seconds of it. It is the loudest PART
seconds until they pick others, and the rest never leaves the room. Only a song that they pick
for the show at half-time themselves plays from the start to the end.

A song is {'id', 'title', 's': seconds, 'bytes', 'from': the second that its part begins at,
'cut': where that part is in the file, 'wave': how loud the part is as it goes on, 'on': the
yes, 'at': the last thing that happened to it, 'gone'}. The id comes from the file, so the same
one can't be there twice, and a phone that lost its signal can send it again. They are a list
of model.Backstage, and all that is too big for it is in model.Track and in pieces
(control/pieces.py).

Where the seconds of an MP3 are is in mp3.py. How loud they are is worked out by the browser
that sends it (site/backstage-tracks.ts), because that takes the sound itself."""

import hashlib
import itertools
import re
import unicodedata

import gigs

PART = 30  # seconds
MOST = 40  # songs
MOST_BYTES = 30 * 1000 * 1000  # App Engine takes 32 MB in one go
TITLE = 60  # letters
TURN = 4  # minutes, and it is the next song's turn

EVERY = 8  # values of the loudness in a second
# From nothing to the loudest moment of the song, half of it in the middle.
LEVELS = '0123456789abcdefghijklmnopqrstuvwxyz'


def id_of(data):
  return hashlib.sha256(data).hexdigest()[:12]


def version(id):
  """What the pieces of its MP3 are called."""
  return 'track-%s' % id


def plain(title):
  """A title without anything that somebody may have typed in another way."""
  text = unicodedata.normalize('NFKD', (title or '').casefold())
  return ''.join(letter for letter in text if letter.isalnum())


def called(name, titles):
  """What a song is called: as the band writes it, when it is one of these titles with
  something more around it."""
  known = {plain(title): title for title in titles}
  short = re.sub(r'\s*[(\[].*', '', name)
  parts = [name, short, *re.split(r'\s+[-–—]\s+', short)]
  found = next((known[plain(part)] for part in parts if plain(part) in known), name)
  return gigs.one_line(found, TITLE)


def clean_loud(text, seconds):
  """The loudness that a browser has sent, as long as the song, or '' without it."""
  length = int(seconds * EVERY)
  if not re.fullmatch('[%s]+' % LEVELS, text or '') or abs(len(text) - length) > 3 * EVERY:
    return ''
  return text[:length].ljust(length, LEVELS[0])


def last_start(seconds):
  """The last second that a part can begin at."""
  return max(0, int(seconds) - PART)


def loudest(loud, seconds):
  """The second that the loudest part begins at. Without knowing, one that is well into
  the song."""
  last = last_start(seconds)
  if not loud:
    return min(last, int(seconds) // 4)
  sums = [0, *itertools.accumulate(LEVELS.index(letter) for letter in loud)]
  at = lambda second: sums[min(second * EVERY, len(loud))]
  return max(range(last + 1), key=lambda second: at(second + PART) - at(second))


def part_from(second, seconds, marks, loud):
  """What changes in a song when its part begins at another second."""
  start = min(max(0, second), last_start(seconds))
  return {
    'from': start,
    'cut': [marks[start], marks[min(start + PART, len(marks) - 1)]],
    'wave': loud[start * EVERY : (start + PART) * EVERY],
  }


def length(track):
  """How many seconds of it the channel plays."""
  return min(PART, int(track['s']))


def there(tracks):
  return [one for one in tracks if not one.get('gone')]


def by_id(tracks, id):
  return next((one for one in there(tracks) if one['id'] == id), None)


def added(tracks, track):
  """All of them with one more on top, or gigs.Wrong: it is there already, or there is no room.
  One that was taken away and comes back needs its yes again."""
  if by_id(tracks, track['id']):
    raise gigs.Wrong('Αυτό το τραγούδι είναι ήδη εδώ.')
  if len(there(tracks)) >= MOST:
    raise gigs.Wrong('Δεν χωράει άλλο τραγούδι. Βγάλε πρώτα ένα.')
  return [track, *(one for one in tracks if one['id'] != track['id'])]


def changed(tracks, id, **values):
  return [one | values if one['id'] == id else one for one in tracks]


def is_shared(tracks):
  """Whether the music director has said yes to all of them, for all that the TV does with one."""
  return all(one['on'] and one.get('mtv') for one in there(tracks))


def all_shared(tracks, yes, at):
  """One yes for all of them, or not one is left with it."""
  return [one if one.get('gone') else one | {'on': yes, 'mtv': yes, 'at': at} for one in tracks]


def swept(tracks, now):
  """(the ones to keep, the ones that nobody can put back any more)."""
  since = (now - gigs.BACK).isoformat()
  over = [one for one in tracks if one.get('gone', since) < since]
  return [one for one in tracks if one not in over], over


def on_air(tracks):
  return [one for one in there(tracks) if one['on']]


def whose_turn(tracks, now):
  """The song that the channel has at this minute, or None."""
  found = on_air(tracks)
  return found[int(now.timestamp()) // 60 // TURN % len(found)] if found else None


def with_title(tracks, titles):
  """The first one on the channel with one of these titles, or None."""
  wanted = {plain(title) for title in titles}
  return next((one for one in on_air(tracks) if plain(one['title']) in wanted), None)


def record_of(title, file):
  """(its place in the file of the band, the record) that has a song of this title, or None."""
  for n, record in enumerate(file['records']):
    if plain(title) in {plain(song['title']) for song in record['songs']}:
      return n, record
  return None


def for_show(file, tracks):
  """What the show at half-time can play: [(record, [{'id', 'title', 's', 'video', 'track'}])].
  track is its MP3, once the channel has it. A song of a record is on YouTube too. One that is
  on no record has only the MP3, and comes first."""
  named = {plain(song['title']) for song in gigs.songs(file)}
  loose = [
    {'id': one['id'], 'title': one['title'], 's': int(one['s']), 'video': '', 'track': one}
    for one in on_air(tracks)
    if plain(one['title']) not in named
  ]
  records = [
    (
      record['title'],
      [
        {'id': song['video'], 'title': song['title'], 's': song['s'], 'video': song['video']}
        | {'track': with_title(tracks, [song['title']])}
        for song in record['songs']
      ],
    )
    for record in file['records']
  ]
  return ([('', loose)] if loose else []) + records


def of_show(file, tracks, halftime):
  """The one that was picked for the show, or the first of the records."""
  found = [song for _record, songs in for_show(file, tracks) for song in songs]
  first = next(song for song in found if song['video'])
  return next((song for song in found if song['id'] == halftime.get('song')), first)


def whole_for_show(song, halftime):
  """The MP3 that the show plays from the start to the end, or None. That is more than what
  the yes was for, so it takes the music director to pick the song for it."""
  return song['track'] if halftime.get('own') else None


def bars(loud, most):
  """The loudness in so many values, the highest of them 1, for a drawing of it."""
  if not loud:
    return [0.3] * most
  step = len(loud) / most
  parts = (loud[int(n * step) : max(int((n + 1) * step), int(n * step) + 1)] for n in range(most))
  values = [sum(map(LEVELS.index, part)) / len(part) for part in parts]
  return [round(value / (max(values) or 1), 2) for value in values]
