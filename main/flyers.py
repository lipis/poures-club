"""What the band of gigs.py says about itself on Poures TV: flyers, as every band has always
stuck them on walls.

Most of them are ready: one for each record in the band's file (band.py), and one for each true
story when the file has any. The music director writes the rest: a picture, a few words, and a
link and a song when there is something to open or to hear. A ready one goes on the channel
with one tap, and with another it comes down. One of their own is there as soon as it is written.

On the channel they take turns, one at a time (control/flyers.py). A record plays its own
music when one of its songs is on the channel anyway (tracks.py).

The list of model.Backstage has only what is up: {'id', 'at'} for a ready one, whose words are
always those of the file, and for one of theirs also 'head', 'line', 'url', 'picture' and
'song'."""

import collections
import hashlib
import re
import uuid

import gigs
import tracks

HEAD = 40  # letters of what it says in big
LINE = 120  # and under it
MOST = 12  # of their own, at once
PICTURES = 12  # of their own that are kept
TURN = 4  # minutes, and it is the turn of the next one
OWN = re.compile(r'own-[0-9a-f]{12}')  # a picture of theirs, from Google Photos

# kind: 'record', 'story' or 'own'. row: the record or the story of the file, or their own.
# picture: its name, '' without one. Those of the file that can be on one are band.OPEN.
Flyer = collections.namedtuple('Flyer', 'id kind row picture')


def id_of(kind, title):
  return '%s-%s' % (kind, hashlib.sha256(title.encode()).hexdigest()[:8])


def ready(file):
  """Those that nobody has to write, the records first."""
  records = [
    Flyer(id_of('record', row['title']), 'record', row, 'cover%d' % n)
    for n, row in enumerate(file['records'])
  ]
  stories = [
    Flyer(id_of('story', row['title']['en']), 'story', row, row['picture'])
    for row in file.get('stories', ())
  ]
  return records + stories


def own(rows):
  """Their own that are up, the newest first."""
  found = [one for one in rows if not one.get('gone') and 'head' in one]
  return [Flyer(one['id'], 'own', one, one['picture']) for one in reversed(found)]


def up(rows, file):
  """All that the channel has, their own first."""
  there = {one['id'] for one in rows if not one.get('gone')}
  return own(rows) + [one for one in ready(file) if one.id in there]


def stamp_of(flyer, rows):
  """When it went up."""
  return next(one['at'] for one in rows if one['id'] == flyer.id)


def all_ready(rows, file, now):
  """The list once every ready one is up, or, when they all are, once they have come down."""
  there = {one.id for one in up(rows, file)}
  names = [one.id for one in ready(file)]
  if there.issuperset(names):
    return [one | {'gone': now.isoformat()} if one['id'] in names else one for one in rows]
  new = [{'id': id, 'at': now.isoformat()} for id in names if id not in there]
  return [one for one in rows if one['id'] not in {row['id'] for row in new}] + new


def whose_turn(rows, file, now):
  found = up(rows, file)
  return found[int(now.timestamp()) // 60 // TURN % len(found)] if found else None


def clean(values, pictures, songs):
  """A new one of their own from what was typed, or gigs.Wrong. pictures: the names of those
  that they can have, songs: the ids."""
  head = gigs.one_line(values.get('head'), HEAD)
  if not head:
    raise gigs.Wrong('Γράψε τι λέει με μεγάλα γράμματα.')
  picture, song = values.get('picture') or '', values.get('song') or ''
  return {
    'id': uuid.uuid4().hex[:8],
    'head': head,
    'line': gigs.one_line(values.get('line'), LINE),
    'url': gigs.link(values.get('url')),
    'picture': picture if picture in pictures else '',
    'song': song if song in songs else '',
  }


def added(rows, one):
  """All of them with one more, or gigs.Wrong when there are too many of their own."""
  rest = [row for row in rows if row['id'] != one['id']]
  if 'head' in one and len(own(rest)) >= MOST:
    raise gigs.Wrong('Έχεις πολλές στον αέρα. Κατέβασε πρώτα μία.')
  return [*rest, one]


def swept(rows, now):
  """Without those that nobody can put back any more."""
  since = (now - gigs.BACK).isoformat()
  return [one for one in rows if one.get('gone', since) >= since]


def song_of(flyer, all_tracks):
  """The song that it plays, only while the channel may have it, or None."""
  if flyer.kind == 'record':
    return tracks.with_title(all_tracks, [song['title'] for song in flyer.row['songs']])
  if flyer.kind == 'own':
    return tracks.by_id(tracks.on_air(all_tracks), flyer.row['song'])
  return None


def kept_pictures(pictures, rows):
  """Their own pictures without the oldest that nothing needs."""
  used = {one.get('picture') for one in rows}
  return [one for n, one in enumerate(pictures) if n < PICTURES or one['name'] in used]
