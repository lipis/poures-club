"""Poures MTV, the channel of Poures TV that has nothing but music (Lipis, 2026-12-31: "Poures mtv
that plays random segments", "non stop"): what there is to say about every song while it is on.

It looks like the music channels of forty years ago, when they still had music: before each song
a few seconds with the sign of the channel, never the same twice in a row, and around the video
a stage, a sofa or a few things that nobody asked to know. How it is played is in site/mtv.ts, and
the words and the drawings are in control/tv_mtv.py and templates/macro/mtv.html.

1. The songs are of bands. The first one came with a file of its own (band.py): its records, with
   the video of every song. The others come in through the studio of the channel (mtv_bands.py).
2. A video plays in the player of YouTube, where the band has put it itself, one tap away from the
   whole song. Nothing of ours lies over its picture, and nobody keeps a copy. An MP3 that a band
   gives for free plays with a video that the channel draws.
3. Whatever it says about a song is true: it is in the file, with whoever has written it, it is
   what the band says of itself, or it is something that one can count. The jokes are the
   potatoes' own.

Plain module: no App Engine imports. Tests in tests/mtv_test.py."""

import collections
import re

FEW = 5  # songs. With less of them nobody asks which one is the longest.

# song, record: rows of the file. number: which one of its record it is, 0 when not all of that is
# here. stories: what the file has about this song or this record, in every language. is_longest,
# is_shortest: of all that the band has made.
Song = collections.namedtuple('Song', 'song record number stories is_longest is_shortest')


def is_single(record):
  """A record with only one song on it."""
  return len(record['songs']) == 1


def names(story, title):
  """Whether a story is about something with this title."""
  told = '%s %s' % (story['title']['en'], story['text']['en'])
  return re.search(r'(?<!\w)%s(?!\w)' % re.escape(title), told) is not None


def songs(file, is_whole=True):
  """Every song of a band as a Song, in the order of its records. is_whole: whether the file has
  all that they have made. Otherwise nobody knows which one is the longest."""
  everything = [
    (record, number, song)
    for record in file['records']
    for number, song in enumerate(record['songs'], 1)
  ]
  long = sorted(song['s'] for _record, _number, song in everything)
  ends = (long[-1], long[0]) if len(long) >= FEW and is_whole else (None, None)
  return [
    Song(
      song,
      record,
      number if is_whole else 0,
      # What is about the song itself comes before what is about its whole record.
      [one for one in file['stories'] if names(one, song['title'])]
      + [
        one
        for one in file['stories']
        if names(one, record['title']) and not names(one, song['title'])
      ],
      song['s'] == ends[0],
      song['s'] == ends[1],
    )
    for record, number, song in everything
  ]


def of_the_band(file):
  """The stories that are about none of its songs and none of its records."""
  titles = {song['title'] for record in file['records'] for song in record['songs']}
  titles |= {record['title'] for record in file['records']}
  return [one for one in file['stories'] if not any(names(one, title) for title in titles)]
