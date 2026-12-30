"""The pictures on a string (control/stream.py): the rules of it, with no App Engine in them.

A member may have a stream of their own in somebody's Google Photos, an album that fills by
itself. Google lets no site look into one: all that a site ever gets is what is picked by hand
in Google's own page. But the search of that page finds an album by its name, so the name is what
is worth knowing, and a link to the album when there is one.

What was picked is kept as a list with the latest first. Each photo is a dict of the few things
that a page needs: its own id, when it was taken ('' when nobody knows), and what tells it from
another one."""

import hashlib
import itertools
from urllib.parse import quote
from urllib.parse import urlsplit

import photo

HOSTS = ('photos.google.com', 'photos.app.goo.gl')
SEARCH = 'https://photos.google.com/search/'
LONGEST = 80  # letters of a name
MOST = 200  # photos of one member


###############################################################################
# The name and the link
###############################################################################
def link_in(word):
  """The address of an album, '' for any other word."""
  url = 'https://' + word if word.startswith(HOSTS) else word
  try:
    parts = urlsplit(url)
  except ValueError:
    return ''
  return url if parts.scheme == 'https' and parts.hostname in HOSTS else ''


def read(text):
  """(the name, the link) in what somebody wrote or pasted. Either may be missing."""
  words = (text or '').split()
  links = [link for link in map(link_in, words) if link]
  name = ' '.join(word for word in words if not link_in(word))
  return name[:LONGEST].strip(), links[0] if links else ''


def way_to(name, url):
  """Where it opens: the album itself, or a search for its name."""
  return url or (SEARCH + quote(name, safe='') if name else '')


###############################################################################
# The photos
###############################################################################
def as_one(photo_id, google_id, taken, look):
  """What is kept of a photo next to its picture."""
  return {
    'id': photo_id,
    'google': mark_of(google_id),
    'at': taken.isoformat(timespec='seconds') if taken else '',
    'look': look,
  }


def mark_of(google_id):
  """Google's own ids are long, and here they only have to be told apart."""
  return hashlib.sha256(google_id.encode()).hexdigest()[:16]


def has(photos, google_id):
  mark = mark_of(google_id)
  return any(one['google'] == mark for one in photos)


def is_in(photos, one):
  """Whether it is there already: the same one, or a copy of it from the same second. Two that
  were taken in a row look alike too, but not at the same second."""
  return any(
    other['google'] == one['google']
    or (one['at'] and other['at'] == one['at'] and photo.alike(other['look'], one['look']))
    for other in photos
  )


def with_more(photos, more):
  """The list with these in their places, without what is there already."""
  photos = list(photos)
  for one in more:
    if len(photos) < MOST and not is_in(photos, one):
      photos.append(one)
  return sorted(photos, key=lambda one: one['at'], reverse=True)


def without(photos, photo_id):
  return [one for one in photos if one['id'] != photo_id]


def by_year(photos):
  """[(the year, or '' for those that don't say, its photos)], the latest first."""
  years = itertools.groupby(photos, key=lambda one: one['at'][:4])
  return [(year, list(ones)) for year, ones in years]
