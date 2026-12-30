"""A DJ set from its link (dj.py): where it is, what it is called there, and what plays it.
Whoever puts one up pastes what their phone gives them to share, with whatever words come
in front of it.

What a site says about a link of its own is there for everybody and takes no key: oEmbed,
https://oembed.com. One that doesn't answer costs nothing but the title. The set is called
what its address says then, and whoever put it up can write a better one.

https://www.mixcloud.com/developers/ and https://www.mixcloud.com/developers/widget/
https://developers.soundcloud.com/docs/oembed and .../docs/html5-widget

Plain module: no App Engine imports."""

import collections
import re
from urllib.parse import parse_qs
from urllib.parse import quote
from urllib.parse import unquote
from urllib.parse import urlsplit
import uuid

import requests

import gigs

TITLE = 80  # letters
TIMEOUT = 8  # seconds
# A video of YouTube, and the one in the address of a player of SoundCloud.
VIDEO = re.compile(r'[A-Za-z0-9_-]{11}')
PLAYER = re.compile(r'https://w\.soundcloud\.com/player/\?[^"\'\s>]+')

# ask: where it says what a link is. play: its player, which starts by itself, for the `what`
# of a set.
Site = collections.namedtuple('Site', 'name ask play')
SITES = {
  'mixcloud': Site(
    'Mixcloud',
    'https://app.mixcloud.com/oembed/',
    'https://player-widget.mixcloud.com/widget/iframe/?hide_cover=1&autoplay=1&feed=%s',
  ),
  'soundcloud': Site(
    'SoundCloud',
    'https://soundcloud.com/oembed',
    'https://w.soundcloud.com/player/?auto_play=true&hide_related=true&show_comments=false'
    '&show_teaser=false&color=%%23f76707&url=%s',
  ),
  'youtube': Site(
    'YouTube',
    'https://www.youtube.com/oembed',
    'https://www.youtube-nocookie.com/embed/%s?autoplay=1&playsinline=1&rel=0',
  ),
}


def _read(address):
  """(which of SITES, the address of the set there, what its player needs), or None. The
  short links that the app of SoundCloud gives don't say what the player needs: None there."""
  try:
    parts = urlsplit(address)
    host = (parts.hostname or '').removeprefix('www.').removeprefix('m.')
  except ValueError:
    return None
  path = [quote(unquote(part), safe='') for part in parts.path.split('/') if part]
  if host == 'mixcloud.com' and len(path) > 1:
    feed = '/%s/' % '/'.join(path[: 3 if path[1] == 'playlists' else 2])
    return 'mixcloud', 'https://www.mixcloud.com' + feed, feed
  if host == 'soundcloud.com' and len(path) > 1:
    url = 'https://soundcloud.com/' + '/'.join(path[:4])
    return 'soundcloud', url, url
  if host == 'on.soundcloud.com' and path:
    return 'soundcloud', 'https://on.soundcloud.com/' + path[0], None
  if host in ('youtube.com', 'music.youtube.com', 'youtu.be'):
    if path[:1] == ['watch']:
      video = parse_qs(parts.query).get('v', [''])[0]
    else:
      at = 0 if host == 'youtu.be' else 1 if path[:1] in (['live'], ['shorts'], ['embed']) else 9
      video = path[at] if len(path) > at else ''
    if VIDEO.fullmatch(video):
      return 'youtube', 'https://www.youtube.com/watch?v=' + video, video
  return None


def find(text):
  """The first set in what was pasted, as _read() gives it, or gigs.Wrong."""
  for word in (text or '').split():
    found = _read(word if '://' in word else 'https://' + word)
    if found:
      return found
  raise gigs.Wrong('Θέλει το link ενός set από Mixcloud, SoundCloud ή YouTube.')


def ask(site, url):
  """What the site says about an address of its own: {} when it doesn't answer, None when
  there is nothing there for the rest of us."""
  try:
    answer = requests.get(
      SITES[site].ask, params={'url': url, 'format': 'json'}, timeout=TIMEOUT
    )
    # On YouTube the other two are a video that is private, or that plays only there. The
    # rest may mean us, and not the set.
    if answer.status_code == 404 or (site == 'youtube' and answer.status_code in (401, 403)):
      return None
    said = answer.json() if answer.ok else {}
  except requests.RequestException, ValueError:
    return {}
  return said if isinstance(said, dict) else {}


def _title(site, url, said):
  title = gigs.one_line(str(said.get('title') or ''), 300)
  if site == 'soundcloud':
    title = title.removesuffix(' by %s' % said.get('author_name'))
  if not title and site != 'youtube':
    # summer-in-the-city-2025
    words = unquote(url.rstrip('/').rpartition('/')[2]).replace('-', ' ').replace('_', ' ')
    title = words[:1].upper() + words[1:]
  return gigs.one_line(title, TITLE) or SITES[site].name


def from_link(text):
  """A new set from what was pasted: {id, site, url, what, title}, or gigs.Wrong."""
  site, url, what = find(text)
  said = ask(site, url)
  if said is None:
    raise gigs.Wrong('Δεν το βρίσκω εκεί. Μήπως είναι ιδιωτικό;')
  if site == 'soundcloud':
    # Its own player knows it by a number, and a set that isn't public by a secret as well.
    player = PLAYER.search(str(said.get('html') or ''))
    query = parse_qs(urlsplit(player[0].replace('&amp;', '&')).query) if player else {}
    what = query.get('url', [what])[0]
    if not what:
      raise gigs.Wrong('Το SoundCloud δεν απαντάει. Βάλε το μεγάλο link, από τον browser.')
  title = _title(site, url, said)
  return {'id': uuid.uuid4().hex[:8], 'site': site, 'url': url, 'what': what, 'title': title}


def player(one):
  """The address of the player of a set."""
  return SITES[one['site']].play % quote(one['what'], safe='')
