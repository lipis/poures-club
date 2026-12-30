"""What the page of road.py says in words about whoever rides: a toast for the holidays and a
line for every other day, how it all began and what came of it, the tale behind a trip, what
the papers wrote about them, and their shop.

All of it comes in the same file, as its `life`, with the drawings and the photos that belong
to it as its `pictures`. Nothing of it is in the code, that only knows its shape: SHAPE. Every
part of it may be missing, and then the page doesn't have it.

A text is there in the LANGS at least, and in one that it hasn't the page has the English.
In some of them a number goes, by its name:
{km} and {up} are the kilometres and the metres up of what it is about, {time} is how long that
took and {year} the one that everybody wishes for.
"""

import base64
import re
from datetime import date
from datetime import datetime

import garmin_club
import i18n
import seasons

PICTURE_BYTES = 1000 * 1000  # the most of one, as an entity holds 1 MB
LETTERS = 800  # the most of a text
LANGS = {'el', 'en', 'es', 'da'}  # what every text of a file needs, and it may have more
# {how the name of a picture ends: (its type, how it begins)}
KINDS = {
  'jpg': ('image/jpeg', re.compile(rb'\xff\xd8\xff')),
  'png': ('image/png', re.compile(rb'\x89PNG\r\n\x1a\n')),
  'webp': ('image/webp', re.compile(rb'RIFF.{4}WEBP', re.DOTALL)),
}


###############################################################################
# The file
###############################################################################
def kind_of(picture):
  """Which of the KINDS it is, or None."""
  return next((kind for kind, (_, start) in KINDS.items() if start.match(picture)), None)


def clean_picture(row):
  """({width, height, kind}, the picture) or ValueError."""
  size = {key: int(row[key]) for key in ('width', 'height')}
  picture = base64.b64decode(row['data'], validate=True)
  if not kind_of(picture) or len(picture) > PICTURE_BYTES or min(size.values()) <= 0:
    raise ValueError('Not a picture')
  return dict(size, kind=kind_of(picture)), picture


def matching(pattern):
  """What a short text of the file has to look like."""

  def check(value, known):
    if not isinstance(value, str) or not re.fullmatch(pattern, value):
      raise ValueError('Not as it should be: %r' % (value,))
    return value

  return check


TEXT = matching(r'(?s)(?=.*\S).{1,%d}' % LETTERS)
LINK = matching(r'https://[^\s"\'<>\\]{4,600}')
PHONE = matching(r'\+\d{8,15}')
DAY = matching(r'\d{4}-\d\d-\d\d( \d\d:\d\d)?')
SPOT = matching(r'[a-z][a-z0-9-]{0,40}')  # the id of a part of the page


def is_words(value):
  """Whether it is the same text in some languages."""
  return isinstance(value, dict) and LANGS <= value.keys() <= set(i18n.LANGUAGES)


def words(value, known):
  """The same in every language."""
  if not is_words(value):
    raise ValueError('Not in every language: %r' % (value,))
  return {lang: TEXT(text, known) for lang, text in value.items()}


def in_lang(value, lang):
  """The one for this language, or the English."""
  return value.get(lang) or value['en']


def picture(value, known):
  if value not in known['pictures']:
    raise ValueError('No such picture: %r' % (value,))
  return value


def row(value, known):
  """The id of a run or a ride."""
  if value not in known['rows']:
    raise ValueError('No such run or ride: %r' % (value,))
  return value


def yes(value, known):
  return value is True


class Each:
  """Any names, each with something of the same shape."""

  def __init__(self, shape):
    self.shape = shape


SAID = {'text': words, 'by': TEXT, 'link': LINK}
PRICED = {'what': words, 'price': words}
# What is in each part, a ? after the name of whatever may be missing. In a list all have the
# same shape.
SHAPE = {
  # Whoever it is about, small, next to whatever they say.
  'face?': picture,
  # What they own, and where it is.
  'academy?': {'place': words, 'line': words, 'titles': [words]},
  # The toast, from Christmas Day to the end of the holidays.
  'wish?': {
    'picture': picture,
    'kicker': words,
    'note?': words,
    'title': [words],
    'lines': [words],
    'short?': words,  # what is on its story picture of all these
    'end': words,
    'end_note?': words,
  },
  # One for each other day, in turns.
  'lines?': [{'picture': picture, 'text': words}],
  # What they say about a part of the page, by its id.
  'says?': Each(words),
  # For whoever has been looking at it for long.
  'nudge?': words,
  # How it all began and went on, the first one first.
  'steps?': {
    'title': words,
    'text': words,
    'says?': words,
    'rows': [
      {
        'picture': picture,
        'at?': DAY,
        'when?': words,  # in the place of a day
        'rows?': [row],
        'title': words,
        'text': words,
        'says': words,
        'to?': SPOT,  # where there is more about it
        'big?': yes,
        'academy?': yes,  # with its logo
      }
    ],
  },
  # The tale of a trip, by the day it began.
  'trips?': Each(
    {
      'title': words,
      'text': words,
      'says?': words,
      'pictures?': [picture],
      'roots?': words,
      'dates?': [{'year': TEXT, 'text': words}],
      'quote?': SAID,
    }
  ),
  # The trips that others followed from home, as they read about them.
  'wall?': {
    'trips': [DAY],
    'name': TEXT,
    'link?': LINK,
    'title': words,
    'text': words,
    'note?': words,
    'posts': [{'at?': DAY, 'where': words, 'text': words, 'picture?': picture}],
  },
  # What the papers wrote, the lead story first, and the names they gave to their own runs.
  'news?': {
    'title': words,
    'rows': [
      {
        'paper': TEXT,
        'at': DAY,
        'link': LINK,
        'picture?': picture,
        'title': words,
        'text?': words,
        'quote?': words,
        'note?': words,
      }
    ],
    'own?': words,
    'titles?': [{'id': row, 'text': words}],
  },
  'shop?': {
    'picture': picture,
    'name': TEXT,
    'kicker': words,
    'title': words,
    'text': words,
    'says': [words],
    'bill': [PRICED],
    'total': PRICED,
    'end': words,
    'address': words,
    'map': LINK,
    'phone': PHONE,
    'link': LINK,
  },
}


def shaped(value, shape, known):
  """Only what has a place in that shape, or ValueError when something of it is missing or is
  not what it should be."""
  if isinstance(shape, Each):
    return {str(name): shaped(one, shape.shape, known) for name, one in value.items()}
  if isinstance(shape, dict):
    found = {}
    for name, inner in shape.items():
      key = name.rstrip('?')
      if value.get(key) is not None:
        found[key] = shaped(value[key], inner, known)
      elif key == name:
        raise ValueError('Nothing for %s' % name)
    return found
  if isinstance(shape, list):
    if not isinstance(value, list):
      raise ValueError('Not a list')
    return [shaped(one, shape[0], known) for one in value]
  return shape(value, known)


def clean(life, pictures, rows):
  """The `life` of an uploaded file, or ValueError. pictures: the names of those in the file.
  rows: its runs and rides."""
  known = {'pictures': set(pictures), 'rows': {one['id'] for one in rows}}
  return shaped(life or {}, SHAPE, known)


###############################################################################
# The page
###############################################################################
def spoken(value, lang):
  """All of it in one language."""
  if isinstance(value, dict):
    if is_words(value):
      return in_lang(value, lang)
    return {key: spoken(one, lang) for key, one in value.items()}
  if isinstance(value, list):
    return [spoken(one, lang) for one in value]
  return value


def fill(text, **numbers):
  """The numbers of a text in their places. Whatever else is in braces stays as it is."""
  return re.sub(r'{(\w+)}', lambda found: str(numbers.get(found[1], found[0])), text)


def filled(value, **numbers):
  """The same for all the texts in it."""
  if isinstance(value, dict):
    return {key: filled(one, **numbers) for key, one in value.items()}
  if isinstance(value, list):
    return [filled(one, **numbers) for one in value]
  return fill(value, **numbers) if isinstance(value, str) else value


def of_day(life, today):
  """What there is to say on that day: the toast, {year, ...}, or the line whose turn it is,
  {day, number, ...}. None without any."""
  year = seasons.new_year(today)
  if year and life.get('wish'):
    return {'year': year, **filled(life['wish'], year=year)}
  lines = life.get('lines')
  if not lines:
    return None
  number = today.toordinal() % len(lines)
  return {'day': today, 'number': number, **lines[number]}


def day_of(text):
  """The day of a DAY."""
  return date.fromisoformat(text[:10])


def clock_of(text):
  """The time of a DAY, or None."""
  return datetime.strptime(text, '%Y-%m-%d %H:%M').time() if len(text) > 10 else None


def km(rows):
  return sum(one['m'] for one in rows) / 1000


def numbers_of(rows):
  """What goes in the text about these runs and rides."""
  number = i18n.format_number
  return {
    'km': number(km(rows)),
    'up': number(sum(one['up'] for one in rows)),
    'time': garmin_club.format_time(sum(one['s'] for one in rows)),
  }


def steps(told, rows):
  """The steps of the story with their numbers in them. row: the run or the ride that a step is
  about. days: the first and the last one that it is about, or None. so_far: the kilometres of
  everything up to then, in `rows`. size: how much of a potato there is by then, from 0 to 1."""
  by_id = {one['id']: one for one in rows}
  found = []
  for index, step in enumerate(told):
    about = [by_id[id] for id in step.get('rows', []) if id in by_id]
    day = day_of(step['at']) if 'at' in step else None
    days = [day_of(one['at']) for one in about] + ([day] if day else [])
    until = str(max(days)) if days else ''
    found.append(
      {
        **filled(step, **numbers_of(about)),
        'day': day,
        'days': (min(days), max(days)) if days else None,
        'row': about[0] if about else None,
        'so_far': km([one for one in rows if one['at'][:10] <= until]),
        'size': index / max(len(told) - 1, 1),
      }
    )
  if found and not found[-1]['day']:  # it goes on
    found[-1]['so_far'] = km(rows)
  return found


def tell(data, today):
  """All of it for the page, in the reader's language, or {} for a file without it. data: the
  file of the page."""
  life = spoken(data.get('life') or {}, i18n.get_lang())
  if not life:
    return {}
  rows = data['runs'] + data['rides']
  by_id = {one['id']: one for one in rows}
  life.update(today=of_day(life, today), new_year=seasons.new_year(today))
  if 'steps' in life:
    life['steps']['rows'] = steps(life['steps']['rows'], rows)
  if 'wall' in life:
    for post in life['wall']['posts']:
      if 'at' in post:
        post.update(day=day_of(post['at']), clock=clock_of(post['at']))
  if 'news' in life:
    for one in life['news']['rows']:
      one['day'] = day_of(one['at'])
    # A run may be gone from a watch that isn't a Garmin.
    life['news']['titles'] = [
      dict(one, row=by_id[one['id']])
      for one in life['news'].get('titles', [])
      if one['id'] in by_id
    ]
  return life
