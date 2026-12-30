"""A hidden page (secret_pages.py) about a friend with a band: a stage whose lights go up
and down, a bus stop, every record, and how it all began, one stop after the other.

As with the other ones, nothing of it is in the code. All of it comes in one file
that the page takes and keeps in the datastore (control/band.py): the names, the
words, the songs, the pictures and even the letters on the bus. clean() has what is in
it. A new file takes the place of the old one: it always has everything.

Whoever waits at the bus stop has a page too, the inside of the bus with old photos on
the wall. The band's page never says so: it is a game, and the way in is to help them
on while the door is open (site/band.ts). It is there for the admins as well, also
while the band's page is private (can_ride()).
"""

from datetime import date
import re

import gigs
import i18n
import my_runs

LANGS = ('el', 'en')  # a file needs both, and may have more
# What the page says, in every language of the file.
WORDS = (
  'kicker',
  'line',
  'love',
  'fan',
  'motto',
  'stop',
  'waiting',
  'aboard',
  'records',
  'story',
  'house_when',
  'house',
  'house_text',
  'door_when',
  'door',
  'door_text',
  'name',
  'name_text',
  'show_when',
  'show',
  'show_text',
  'doctor_when',
  'doctor',
  'doctor_text',
  'people',
  'next',
  'end',
)
# And one for the cover of each record and for each of the old photos.
PICTURES = ('hero', 'live', 'people', 'share')
# A file may have the photo at the top in other light too: only the blue ones, only the
# pink ones, and with the neon sign off. Then the lights go round (band.css).
LIGHTS = ('blue', 'pink', 'off')
# What of all that may be seen outside of the page (flyers.py): the covers, and where the band
# plays or stands.
OPEN = re.compile(r'cover\d+|live|hero|people')
RECORDS = 12  # at most
PHOTOS = 24
STORIES = 24
VIDEO = re.compile(r'[\w-]{11}')
ICON = re.compile(r'[a-z0-9-]{1,30}')
OUTLINE = re.compile(r'[MLHVCSQTAZmlhvcsqtaz\d ,.-]{1,60000}')  # the d of an SVG path


def can_add(user_db):
  """Who adds the file: the one who made the page."""
  return my_runs.is_owner(user_db)


def can_ride(user_db):
  """Who sees the inside of the bus also while the band's page is private."""
  return bool(user_db and user_db.active and user_db.admin)


def text_of(value, most=200):
  """A text of the file, or ValueError without any."""
  if not isinstance(value, str) or not value.strip():
    raise ValueError('No text')
  return value.strip()[:most]


def in_langs(value, most=200):
  """{language: text}."""
  if not set(LANGS) <= set(value):
    raise ValueError('A language is missing')
  return {str(lang)[:5]: text_of(text, most) for lang, text in value.items()}


def told(value, lang):
  """The one for this language, or the English."""
  return value.get(lang) or value['en']


def said(words, keys, needed):
  """{language: {key: text}} for the languages that a file needs, and any other that it has."""
  if not set(needed) <= set(words):
    raise ValueError('A language is missing')
  langs = [lang for lang in i18n.LANGUAGES if lang in words]
  return {lang: {key: text_of(words[lang][key], 1000) for key in keys} for lang in langs}


def link_of(value):
  url = text_of(value, 300)
  if not url.startswith('https://'):
    raise ValueError('Not a link')
  return url


def matching(pattern, value):
  if not pattern.fullmatch(str(value)):
    raise ValueError('Not a %s' % pattern.pattern)
  return value


def song(row):
  return {
    'title': text_of(row['title']),
    's': int(row['s']),
    'video': matching(VIDEO, row['video']),
    'note': in_langs(row['note'], 300) if row.get('note') else None,
  }


def story(row):
  """Something true about the band, for a flyer (flyers.py): source and url are who tells it."""
  return {
    'year': int(row['year']) if row.get('year') else None,
    'title': in_langs(row['title'], 40),
    'text': in_langs(row['text'], 120),
    'picture': matching(OPEN, row['picture']),
    'source': text_of(row['source'], 40),
    'url': link_of(row['url']),
  }


def night(row):
  """A concert of theirs that has been (gigs.py). Whoever runs their room only says yes to it."""
  return {
    'stage': gigs.STAGES[row['stage']].key,
    'where': text_of(row['where'], gigs.WHERE),
    'day': date.fromisoformat(row['day']).isoformat(),
  }


def words_of(words):
  found = {key: text_of(words[key], 1500) for key in WORDS}
  # What happens to whoever waits for the bus, one for each that goes by.
  found['buses'] = [text_of(bus) for bus in words['buses']]
  if not found['buses']:
    raise ValueError('No bus')
  return found


def clean(data):
  """An uploaded file without its pictures, or ValueError. It is {name, band, lettering,
  since, house, door, show, words, years, papers, records, people, quote, links,
  photos, stories, gigs}: lettering is the name of the band as it is painted on the bus, since the
  year the wait for that bus began, house and door the numbers on two doors, show a concert
  they went to and photos how many old ones there are. It may have no stories and no gigs."""
  try:
    if not set(LANGS) <= set(data['words']):
      raise ValueError('A language is missing')
    found = {
      'name': text_of(data['name']),
      'band': text_of(data['band']),
      'lettering': {
        'path': matching(OUTLINE, data['lettering']['path']),
        'width': float(data['lettering']['width']),
        'height': float(data['lettering']['height']),
      },
      'since': int(data['since']),
      'house': text_of(data['house'], 4),
      'door': text_of(data['door'], 4),
      'show': {
        'name': text_of(data['show']['name']),
        'place': text_of(data['show']['place']),
        'date': text_of(data['show']['date'], 10),
        'acts': [text_of(act) for act in data['show']['acts']],
      },
      'words': {str(lang)[:5]: words_of(words) for lang, words in data['words'].items()},
      'years': [
        {'year': int(row['year']), 'text': in_langs(row['text'], 300)} for row in data['years']
      ],
      'papers': [
        {
          'year': int(row['year']),
          'title': text_of(row['title']),
          'where': text_of(row['where']),
          'url': link_of(row['url']),
        }
        for row in data['papers']
      ],
      'records': [
        {
          'title': text_of(row['title']),
          'year': int(row['year']),
          'url': link_of(row['url']),
          'songs': [song(one) for one in row['songs']],
        }
        for row in data['records']
      ],
      'people': [
        {'name': text_of(row['name']), 'plays': in_langs(row['plays'])} for row in data['people']
      ],
      'quote': {
        'text': text_of(data['quote']['text']),
        'who': text_of(data['quote']['who']),
        'url': link_of(data['quote']['url']),
      },
      'links': [
        {
          'name': text_of(row['name']),
          'icon': matching(ICON, row['icon']),
          'url': link_of(row['url']),
        }
        for row in data['links']
      ],
      'photos': min(max(int(data['photos']), 0), PHOTOS),
      'stories': [story(row) for row in data.get('stories', ())][:STORIES],
      'gigs': [night(row) for row in data.get('gigs', ())],
      'lights': [light for light in LIGHTS if light in data['pictures']],
    }
  except (ArithmeticError, AttributeError, LookupError, TypeError, ValueError) as error:
    raise ValueError('Not a file of a band') from error
  if not 0 < len(found['records']) <= RECORDS or not all(row['songs'] for row in found['records']):
    raise ValueError('No songs in it')
  if not {row['picture'] for row in found['stories']} <= set(pictures(found)):
    raise ValueError('A picture is missing')
  return found


def pictures(found):
  """The names of all the pictures that a file needs."""
  return [
    *PICTURES,
    *found.get('lights', ()),
    *('cover%d' % n for n in range(len(found['records']))),
    *('photo%d' % n for n in range(found['photos'])),
  ]


def length(songs):
  return sum(one['s'] for one in songs)


def clock(seconds):
  return '%d:%02d' % divmod(seconds, 60)
