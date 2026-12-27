"""The hidden page /4/, about a friend with a band: a stage, a bus stop, the door
where it all began, guitar strings to play and every record.

As with /1/, /2/ and /3/, nothing of it is in the code. All of it comes in one file
that the page takes and keeps in the datastore (control/band.py): the names, the
words, the songs and the pictures. clean() has what is in it. A new file takes the
place of the old one: it always has everything.

It starts closed: only the one who made it sees it (can_see()), as every page about
somebody does until it gets a link of its own to share.
"""

import re

import my_runs

ADDRESS = '/4/'  # the only place that says it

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
  'door',
  'door_text',
  'name',
  'name_text',
  'doctor',
  'doctor_text',
  'strings',
  'records',
  'people',
  'end',
)
PICTURES = ('hero', 'live', 'people', 'share')  # and one for the cover of each record
RECORDS = 12  # at most
VIDEO = re.compile(r'[\w-]{11}')
ICON = re.compile(r'[a-z0-9-]{1,30}')


def can_see(user_db):
  """Only the one who made it, who adds its file too."""
  return my_runs.is_owner(user_db)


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


def words_of(words):
  found = {key: text_of(words[key], 1500) for key in WORDS}
  # What happens to whoever waits for the bus, one for each that goes by.
  found['buses'] = [text_of(bus) for bus in words['buses']]
  if not found['buses']:
    raise ValueError('No bus')
  return found


def clean(data):
  """An uploaded file without its pictures, or ValueError. It is {name, band, since,
  door, words, years, papers, records, people, quote, links}, where since is the year
  the wait for the bus began and door the number on it."""
  try:
    if not set(LANGS) <= set(data['words']):
      raise ValueError('A language is missing')
    found = {
      'name': text_of(data['name']),
      'band': text_of(data['band']),
      'since': int(data['since']),
      'door': text_of(data['door'], 4),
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
    }
  except (ArithmeticError, AttributeError, LookupError, TypeError, ValueError) as error:
    raise ValueError('Not a file of a band') from error
  if not 0 < len(found['records']) <= RECORDS or not all(row['songs'] for row in found['records']):
    raise ValueError('No songs in it')
  return found


def pictures(found):
  """The names of all the pictures that a file needs."""
  return [*PICTURES, *('cover%d' % n for n in range(len(found['records'])))]


def length(songs):
  return sum(one['s'] for one in songs)


def clock(seconds):
  return '%d:%02d' % divmod(seconds, 60)
