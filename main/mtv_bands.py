"""The bands of Poures MTV, as whoever runs the channel has them in its studio (Lipis, 2026-12-31:
"adding bands should be a feature", "the actual names and albums", "if you're up to share it for
free").

1. A band has a name, records and songs. A song has an MP3 that the band gives, or the video that it
   has on YouTube, or both. One with an MP3 needs no video: the channel draws one
   (site/mtv-clip.ts).
2. No MP3 is on the air before the band has said yes: the music is its own, and it shares it for
   free. That is one yes for all of its MP3s, with whoever wrote it down and when. Once it is
   taken back nobody hears any of them. A video needs none, it is where the band has put it itself.
3. An MP3 says what it is called, on which record and in which year (mp3.py), so whoever brings a
   whole record in finds everything in its place. What it says wrong they write by hand.
4. How a band is on the channel is up to the band: in which set, how often, what the presenter says
   before it, what the world should know about it and where to find it.
5. One band was here before all this, with a file of its own (band.py). In the studio it has
   whatever the others have, and its songs stay where they are.
6. A band can do all that is its own by itself, and with no account: whoever runs the channel sends
   it a pass, a link that opens the page of that band and nothing else (control/mtv_pass.py).
7. A band of the Studio (studio.py) is here too, with the same records and songs. Nobody brings an
   MP3 twice.
8. A band can have its whole discography here before any of its MP3s: a list of its records and
   their songs, as somebody writes one (read_list()). An MP3 that comes later finds its song by
   the title, and until then the song is only a line that nobody can play.
9. A record that isn't out yet is 'soon'. Nobody but the band and whoever looks after it hears
   its songs, or sees what they or the record are called.

A record is {'id', 'title', 'year': or 0, 'cover': the version of its picture or '', 'soon': or
without it, 'gone'}. A
song is {'id', 'record': the id of its record, 'title', 's': seconds, 'place': its number on the
record or 0, 'video': its id on YouTube or '', 'mp3': {'id', 'bytes'} or None, 'came': the day that it
came here, which the first ones don't have, 'gone'}. They are two lists of model.MtvBand. 'gone' is for as long as it can be put back (gigs.BACK).

Plain module: no App Engine imports. Tests in tests/mtv_bands_test.py."""

import hashlib
import hmac
import re
import uuid

import gigs
import tracks

FIRST = 'first'  # the ref of the band with a file of its own
NAME = 50  # letters
LINE = 90
FACT = 160
FACTS = 8  # lines
MOST = 200  # songs of a band, as many as the Beatles came close to
MOST_BANDS = 30
YEARS = range(1950, 2100)
SECONDS = range(20, 20 * 60)  # that a video may last
# The sets of the channel (site/mtv.ts), and '' for all of them, one after the other.
LOOKS = ('', 'stage', 'sofa', 'popup', 'big')
AT_THE_END = 1000  # the place of a song without a number
BAND = 'band'  # whose yes it is, when the band has said it by itself
# A list of records: 'Laundry (2019)' or 'Laundry (soon)', and under it '1. Soap 3:45', which may
# have the link of its video behind it.
RECORD_LINE = re.compile(r'(.+?)\s*\((\d{4}|soon|coming soon|έρχεται|σύντομα)\)', re.IGNORECASE)
SONG_LINE = re.compile(r'(?:\d{1,3}[.)]\s*)?(.+?)\s+\(?(\d{1,2}:\d\d)\)?(?:\s+(https?://\S+))?')
# As in (Official Video), [Lyric video] or (Audio), behind the title of a song.
ABOUT_A_VIDEO = r'\s*[(\[][^)\]]*\b(official|lyrics?|video|audio|clip|hd|4k)\b[^)\]]*[)\]]'


def new_id():
  return uuid.uuid4().hex[:8]


def version(ref, id):
  """What the pieces of an MP3 are called, and its model.Track."""
  return 'mtv-%s-%s' % (ref, id)


###############################################################################
# The pass
###############################################################################
def with_pass(secret, ref, n):
  """A band in the addresses that it gets: its ref, and behind it the pass that opens them. n: how
  many it had before this one, and none of those opens anything any more. It is worked out from
  the secret key of the site, so nobody can guess it and it is nowhere to be read."""
  text = 'mtv-pass:%s:%d' % (ref, n)
  return '%s-%s' % (ref, hmac.new(secret, text.encode(), hashlib.sha256).hexdigest()[:20])


def ref_of(way):
  """Which band an address is about, with a pass behind it or without."""
  return way.partition('-')[0]


def is_with_pass(way):
  return '-' in way


###############################################################################
# What a band has
###############################################################################
def of_record(songs, id):
  """The songs of one record, in the order that they have on it."""
  found = [one for one in tracks.there(songs) if one['record'] == id]
  return sorted(found, key=lambda one: one['place'] or AT_THE_END)


def out(records):
  """The ones that everybody may know of."""
  return [one for one in tracks.there(records) if not one.get('soon')]


def has_soon(records):
  return any(one.get('soon') for one in tracks.there(records))


def songs_out(records, songs):
  """The songs of those."""
  ids = {one['id'] for one in out(records)}
  return [one for one in tracks.there(songs) if one['record'] in ids]


def in_order(records, songs):
  """[(record, its songs)], the newest record first. One without any song is still there, for as
  long as nobody takes it down."""
  found = sorted(tracks.there(records), key=lambda one: -one['year'])
  return [(one, of_record(songs, one['id'])) for one in found]


def is_alone(records, songs, song):
  """Whether it came out as a record of its own, with nothing else on it."""
  record = tracks.by_id(records, song['record'])
  its = of_record(songs, song['record'])
  return (
    bool(record) and len(its) == 1 and tracks.plain(record['title']) == tracks.plain(song['title'])
  )


def named(rows, title):
  """The one of them with this title, however somebody has typed it, or None."""
  wanted = tracks.plain(title)
  return next((one for one in tracks.there(rows) if tracks.plain(one['title']) == wanted), None)


def titles(songs):
  return [one['title'] for one in tracks.there(songs)]


def with_song(records, songs, new, at='', record='', year=0):
  """(the records, the songs) with one more, or gigs.Wrong. new: a song without its record. at: the
  record that they have put it on. Otherwise it goes on the one that it says itself (record, with
  its year), and with neither it came out alone.

  One that is there with only a video gets its MP3 like this, and the other way round."""
  there = [one for one in tracks.there(songs) if one['record'] == at] if at else songs
  same, has = named(there, new['title']), 'mp3' if new['mp3'] else 'video'
  if tracks.by_id(songs, new['id']) or (new['mp3'] and has_mp3(songs, new['mp3']['id'])):
    raise gigs.Wrong('Αυτό το τραγούδι είναι ήδη εδώ.')
  if same and not same[has]:
    more = {has: new[has], **({'s': new['s']} if new['mp3'] else {})}
    if is_empty(same) and new.get('came'):
      more['came'] = new['came']
    return records, tracks.changed(songs, same['id'], **more)
  # The ones that can still come back take up room too, but not for long (gigs.BACK).
  if len(tracks.there(songs)) >= MOST or len(songs) >= 2 * MOST:
    raise gigs.Wrong('Δεν χωράει άλλο τραγούδι. Βγάλε πρώτα ένα.')
  if not at:
    title = gigs.one_line(record or new['title'], tracks.TITLE)
    known = named(records, title)
    if not known:
      known = {'id': new_id(), 'title': title, 'year': year if year in YEARS else 0, 'cover': ''}
      records = [known, *records]
    at = known['id']
  rest = [one for one in songs if one['id'] != new['id']]
  return records, [*rest, new | {'record': at}]


def read_list(text):
  """[({'title', 'year', 'soon'}, [{'title', 's', 'link'}])] of a list of records, or gigs.Wrong
  with the line that is neither a record nor a song."""
  found = []
  for line in filter(None, (' '.join(line.split()) for line in (text or '').splitlines())):
    if song := SONG_LINE.fullmatch(line):
      if not found:
        raise gigs.Wrong('Πρώτα ο δίσκος, και από κάτω τα τραγούδια του.', line)
      title, clock, link = song.groups()
      found[-1][1].append({'title': title_of(title), 's': seconds_of(clock), 'link': link or ''})
    elif record := RECORD_LINE.fullmatch(line):
      title, when = record.groups()
      year = year_of(when) if when.isdecimal() else 0
      found.append(({'title': title_of(title), 'year': year, 'soon': not year}, []))
    else:
      raise gigs.Wrong('Αυτό δεν είναι ούτε δίσκος ούτε τραγούδι.', line)
  if not found:
    raise gigs.Wrong('Γράψε πρώτα έναν δίσκο.')
  return found


def with_list(records, songs, found, video_of):
  """(the records, the songs) with all that is in a list (read_list()). What is here already stays as
  it is and gets only what it doesn't have, so the same list twice is one. video_of: the id of a
  video, out of its link."""
  for about, its in found:
    record = named(records, about['title'])
    if not record:
      soon = {'soon': True} if about['soon'] else {}
      record = {'id': new_id(), 'title': about['title'], 'year': about['year'], 'cover': '', **soon}
      records = [*records, record]
    elif about['year'] and not record['year']:
      records = tracks.changed(records, record['id'], year=about['year'])
    for place, one in enumerate(its, 1):
      video = video_of(one['link']) if one['link'] else ''
      known = named(of_record(songs, record['id']), one['title'])
      if known:
        more = {'place': known['place'] or place, 'video': known['video'] or video}
        songs = tracks.changed(songs, known['id'], **more)
        continue
      if len(tracks.there(songs)) >= MOST or len(songs) >= 2 * MOST:
        raise gigs.Wrong('Δεν χωράει άλλο τραγούδι. Βγάλε πρώτα ένα.')
      new = {'id': new_id(), 'record': record['id'], 'title': one['title'], 's': one['s']}
      songs = [*songs, new | {'place': place, 'video': video, 'mp3': None}]
  return records, songs


def is_empty(song):
  """Whether it is only a line of a list so far."""
  return not song['mp3'] and not song['video']


def came_out(songs, id, day):
  """The songs once a record of them is out: what is on it is news of that day."""
  return [
    one | {'came': day} if one['record'] == id and not is_empty(one) else one for one in songs
  ]


def has_mp3(songs, id):
  """The song that this MP3 is of, or None."""
  return next(
    (one for one in tracks.there(songs) if one['mp3'] and one['mp3']['id'] == id),
    None,
  )


def plays(song, off, yes):
  """Whether a song may be on the air. off: the ones that somebody has turned off. yes: whether the
  band has said it."""
  return song['id'] not in off and bool(song['video'] or (song['mp3'] and yes))


def on_air(row):
  """How many songs of a band of the studio (a model.MtvBand) the channel plays."""
  songs = songs_out(row.records, row.songs) if row.is_on else []
  return sum(plays(one, row.off, bool(row.yes)) for one in songs)


def is_new(year, today):
  """Whether a song that came out then can still have its premiere. 0: nobody knows."""
  return not year or year >= today.year - 1


def file_of(name, records, songs, off, yes):
  """All that the channel plays of a band, in the shape that the first one's own file has. The MP3
  of a song is in it only when it may be heard."""
  found = []
  for record, its in in_order(out(records), songs):
    on = [
      {
        'id': one['id'],
        'title': one['title'],
        's': one['s'],
        'video': one['video'],
        'mp3': one['mp3']['id'] if one['mp3'] and yes else '',
        'note': None,
      }
      for one in its
      if plays(one, off, yes)
    ]
    if on:
      found.append({**record, 'songs': on})
  return {'band': name, 'records': found, 'stories': []}


def swept(rows, now):
  """(the ones to keep, the ones that nobody can put back any more), of songs or of records."""
  return tracks.swept(rows, now)


###############################################################################
# What they write
###############################################################################
def clean(what, text):
  """One of the things that they set, as it is kept, or gigs.Wrong."""
  text = text or ''
  if what == 'name':
    if not gigs.one_line(text, NAME):
      raise gigs.Wrong('Πώς τη λένε την μπάντα;')
    return gigs.one_line(text, NAME)
  if what == 'line':
    return gigs.one_line(text, LINE)
  if what == 'url':
    return gigs.link(text)
  if what == 'facts':
    lines = (gigs.one_line(line, FACT) for line in text.splitlines())
    return [line for line in lines if line][:FACTS]
  if what == 'look' and text in LOOKS:
    return text
  if what in ('often', 'is_on') and text in ('0', '1'):
    return text == '1'
  raise ValueError(what)


def title_of(text):
  if not gigs.one_line(text, tracks.TITLE):
    raise gigs.Wrong('Θέλει έναν τίτλο.')
  return gigs.one_line(text, tracks.TITLE)


def of_video(text, band):
  """What a song is called, out of the title of its video: without the name of the band in front,
  and without what only says that this is a video."""
  text = gigs.one_line(text, 200)
  short = re.sub(ABOUT_A_VIDEO, '', text, flags=re.IGNORECASE)
  first, *rest = re.split(r'\s+[-–—|:]\s+', short, maxsplit=1)
  if rest and tracks.plain(first) == tracks.plain(band):
    short = rest[0]
  return short.strip(' "“”«»') or text


def year_of(text):
  """A year, 0 for whoever doesn't know it, or gigs.Wrong."""
  text = (text or '').strip()
  if text and not (text.isdecimal() and int(text) in YEARS):
    raise gigs.Wrong('Η χρονιά θέλει τέσσερα ψηφία.')
  return int(text or 0)


def seconds_of(text):
  """3:45 as seconds, or gigs.Wrong."""
  minutes, colon, seconds = (text or '').strip().partition(':')
  if colon and minutes.isdecimal() and seconds.isdecimal() and int(seconds) < 60:
    found = int(minutes) * 60 + int(seconds)
    if found in SECONDS:
      return found
  raise gigs.Wrong('Πες μας πόσο κρατάει, όπως 3:45.')
