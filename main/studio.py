"""The Studio, the club that produces bands: all of their records, their tours, and a place for both
on Poures TV and Poures Radio.

1. A band of the Studio is a band of Poures MTV (mtv_bands.py), so an MP3 is brought once and is
   everywhere. What is only of the Studio is when the band signed, its deal and the dates of its tour
   (model.MtvBand).
2. The deal is one yes, and only the band can say it. It says more than the one of the channel, where
   a part of a song plays at a time: here everybody hears whole songs, on the page of the band and on
   the radio. So whoever says it says that other one too. Once it is taken back nobody hears anything
   anywhere any more, and the page of the band is closed.
3. What the Studio promises for it: Poures MTV plays them all day, Poures Radio plays a few of their
   songs every hour from the start to the end (on_radio()), and their next concert is on both.
4. A date of the tour has a day and a place, and a link for the tickets while it is ahead. The ones
   that are over are written down in the same way, and nobody has to move one from here to there.
5. A band does all of that by itself with its pass, and with no account (control/mtv_pass.py).
   Whoever runs the club does the same for it.

A date is {'id', 'day', 'where', 'url', 'gone'}. 'gone' is for as long as it can be put back
(gigs.BACK).

Plain module: no App Engine imports. Tests in tests/studio_test.py."""

import datetime
import hashlib

import gigs
import mtv_bands
import tracks

CLUB = 'studio'
MOST = 60  # dates that are ahead
MOST_PAST = 300  # and of those that are over

# The radio. An hour of it has so many places for whole songs, and no band has more than its share.
PLACES = 6
SHARE = 3
LONGEST = 10 * 60  # seconds of a song. After that somebody has to read the news
PICTURE = 96  # parts of a song, each from 0 to 9, as in station_files.json


###############################################################################
# The tour
###############################################################################
def clean(values, today):
  """A new date from what was typed, or gigs.Wrong."""
  if not (values.get('day') or '').strip():
    raise gigs.Wrong('Πότε παίζετε;')
  # It is a concert as the ones of gigs.py, which say on what kind of a stage.
  gig = gigs.clean({**values, 'stage': next(iter(gigs.STAGES))}, today)
  del gig['stage']
  return gig


def added(dates, date, today):
  """All of them with one more, or gigs.Wrong when there is no room. The same one twice is one, and
  the second time it may bring the tickets along."""
  for one in dates:
    if not one.get('gone') and (one['day'], one['where']) == (date['day'], date['where']):
      return tracks.changed(dates, one['id'], url=date['url'] or one['url'])
  if gigs.is_over(date, today):
    if len(gigs.past(dates, today)) >= MOST_PAST:
      raise gigs.Wrong('Η ιστορία γέμισε. Βγάλε πρώτα μια βραδιά.')
  elif len(gigs.coming(dates, today)) >= MOST:
    raise gigs.Wrong('Τόσες βραδιές μπροστά, και δεν χωράει άλλη. Βγάλε πρώτα μία.')
  return [*dates, date]


def next_date(dates, today):
  return next(iter(gigs.coming(dates, today)), None)


def by_year(dates, today):
  """[(year, its dates)] of the ones that are over, the last one first."""
  years = {}
  for one in gigs.past(dates, today):
    years.setdefault(gigs.day_of(one).year, []).append(one)
  return list(years.items())


###############################################################################
# The bands
###############################################################################
def is_out(row):
  """Whether everybody can see a band of the Studio (a model.MtvBand): it has said yes to the deal."""
  return bool(row.signed and row.deal and not row.gone)


def was_on_mtv(row):
  """Whether Poures MTV had this band before the Studio did."""
  return bool(row.signed) and row.signed - row.created > datetime.timedelta(minutes=1)


def years(records):
  """(the year of the first record, the one of the last), or None when nobody has written any."""
  found = sorted(one['year'] for one in tracks.there(records) if one['year'])
  return (found[0], found[-1]) if found else None


def arrivals(records, songs):
  """[(the day, a record)], the last day first: what a band has brought, one for every day that it
  brought something. With more records on the same day it is the newest of them."""
  days = {}
  for record, its in discography(records, songs):
    for day in {one.get('came') for one in its}:
      days.setdefault(day, record)
  return sorted(((day, record) for day, record in days.items() if day), key=lambda one: one[0])[
    ::-1
  ]


def same(name, rows):
  """The band that somebody has typed the name of, when there is one already, or None."""
  wanted = tracks.plain(name)
  return next((row for row in rows if tracks.plain(row.name) == wanted), None)


###############################################################################
# On the radio
###############################################################################
def _nth(*about):
  """A number that is the same one on every server, and that nobody can tell before."""
  return int.from_bytes(hashlib.sha256(':'.join(map(str, about)).encode()).digest()[:6], 'big')


def on_radio(songs, hour):
  """What the radio plays of the bands in one hour (site/station-clock.ts): [(its place, the
  ref of a band, its song)]. songs: [(the ref of a band, a song)]. hour: since 1970.

  The bands take turns, and no song is on twice in an hour. It is the same for everybody who asks,
  and when a song comes or goes the others stay where they are, as far as that is possible: somebody
  may be listening to one of them."""
  bands = {}
  for ref, song in songs:
    if song['s'] <= LONGEST:
      bands.setdefault(ref, []).append(song)
  lists = [
    [(ref, one) for one in sorted(its, key=lambda one: _nth(hour, one['id']))[:SHARE]]
    for ref, its in sorted(bands.items(), key=lambda item: _nth(hour, item[0]))
  ]
  # One of each, and then the second one of each.
  found = [its[n] for n in range(SHARE) for its in lists if n < len(its)][:PLACES]
  return [(n * PLACES // len(found), ref, song) for n, (ref, song) in enumerate(found)]


def picture(loud):
  """How loud each part of a song is, for the radio to draw. Without knowing, all of it the same."""
  if not loud:
    return '5' * PICTURE
  return ''.join(str(min(9, round(one * 9))) for one in tracks.bars(loud, PICTURE))


###############################################################################
# What the page of a band begins with
###############################################################################
def discography(records, songs):
  """[(record, its songs)], the newest first, without the ones that have nothing on them and
  the ones that aren't out yet."""
  return [(one, its) for one, its in mtv_bands.in_order(mtv_bands.out(records), songs) if its]
