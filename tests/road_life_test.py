import base64
import copy
from datetime import date
from datetime import time
import io
import os
import sys
from types import SimpleNamespace
import unittest
from unittest import mock

MAIN = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'main')
sys.path.insert(0, MAIN)

from PIL import Image

from my_runs_test import run
from road_test import clean, photo, ride

import i18n
import road_jokes
import road_life
import road_life_story

RIDER = SimpleNamespace(name='Anna Example', nickname='')
NEW_YEAR, ANY_DAY = date(2026, 12, 31), date(2027, 3, 1)


def say(text):
  """The same in every language: 'Hello' is 'Hello-el' and so on."""
  return {lang: '%s-%s' % (text, lang) for lang in i18n.LANGUAGES}


def drawing(kind='PNG', size=(60, 80)):
  out = io.BytesIO()
  Image.new('RGB', size, (240, 62, 62)).save(out, kind)
  return out.getvalue()


def picture(kind='PNG', width=60, height=80):
  data = base64.b64encode(drawing(kind, (width, height))).decode()
  return {'width': width, 'height': height, 'data': data}


# All made up, one of everything.
PICTURES = {
  'face': picture('WEBP'),
  'glass': picture('WEBP', 70, 100),
  'seed': picture(),
  'print': picture('JPEG', 90, 60),
}
RUNS = [run(1, '2020-01-05', 5000, up=300), run(2, '2021-05-02', 42000, up=700)]
RIDES = [ride(3, '2022-08-01', 100000), ride(4, '2023-08-01', 53000)]
STEP = {'picture': 'seed', 'title': say('Title'), 'text': say('Text'), 'says': say('Says')}
LIFE = {
  'face': 'face',
  'academy': {'place': say('Town'), 'line': say('Owner'), 'titles': [say('Boss')]},
  'wish': {
    'picture': 'glass',
    'kicker': say('To {year}'),
    'title': [say('One'), say('Two'), say('Three')],
    'lines': [say('Drink'), say('And run')],
    'end': say('Cheers'),
  },
  'lines': [{'picture': 'seed', 'text': say('Line %d' % n)} for n in range(3)],
  'says': {'climb': say('Up')},
  'nudge': say('Go out'),
  'steps': {
    'title': say('How it all began'),
    'text': say('And went on'),
    'says': say('Look'),
    'rows': [
      dict(STEP, when=say('Before'), at='2019-05-05'),
      dict(STEP, at='2021-05-02', rows=[2], text=say('{km} km, {up} up, {time}, {other}')),
      dict(STEP, at='2023-08-01 07:30', rows=[3, 4], text=say('{km} km'), to='wall', big=True),
      dict(STEP, when=say('Now'), academy=True),
    ],
  },
  'trips': {
    '2022-08-01': {
      'title': say('Far away'),
      'text': say('It was far'),
      'pictures': ['print'],
      'dates': [{'year': '1900', 'text': say('Long ago')}],
      'quote': {'text': say('Never again'), 'by': 'The Example', 'link': 'https://example.org/1'},
    }
  },
  'wall': {
    'trips': ['2022-08-01'],
    'name': 'A wheel',
    'title': say('The wall'),
    'text': say('Whoever followed'),
    'posts': [
      {'at': '2022-08-01 06:11', 'where': say('Start'), 'text': say('Off'), 'picture': 'print'},
      {'where': say('Nowhere'), 'text': say('Lost')},
    ],
  },
  'news': {
    'title': say('In the news'),
    'rows': [
      {
        'paper': 'The Example',
        'at': '2022-08-0%d' % n,
        'link': 'https://example.org/%d' % n,
        'title': say('Headline %d' % n),
        **({'picture': 'print'} if n != 3 else {'quote': say('Well')}),
      }
      for n in range(1, 6)
    ],
    'own': say('Own'),
    'titles': [{'id': 2, 'text': say('A run')}],
  },
  'shop': {
    'picture': 'seed',
    'name': 'Example Sports',
    'kicker': say('Shop'),
    'title': say('Shop title'),
    'text': say('Shop text'),
    'says': [say('Buy')],
    'bill': [{'what': say('A word'), 'price': say('free')}],
    'total': {'what': say('Total'), 'price': say('a smile')},
    'end': say('Bye'),
    'address': say('Street 1'),
    'map': 'https://example.org/map',
    'phone': '+301234567890',
    'link': 'https://example.org/shop',
  },
}


def cleaned(life, pictures=PICTURES):
  return road_life.clean(life, pictures, RUNS + RIDES)


def file(life=LIFE, pictures=PICTURES):
  """The file of the page, as control/road.py has it."""
  runs, rides, rest, _jpegs = clean(RUNS, RIDES, life=life, pictures=pictures)
  return dict(rest, runs=runs, rides=rides)


def tell(life=LIFE, today=NEW_YEAR, lang='en'):
  with mock.patch.object(i18n, 'get_lang', return_value=lang):
    return road_life.tell(file(life), today)


class FileTest(unittest.TestCase):
  def test_what_is_kept_of_it(self):
    self.assertEqual(cleaned(LIFE), LIFE)
    self.assertEqual(cleaned(None), {})
    # Any part of it may be missing, and what has no place there goes.
    for name in LIFE:
      rest = {key: value for key, value in LIFE.items() if key != name}
      self.assertEqual(cleaned(dict(rest, another='one')), rest)
    step = dict(STEP, colour='red')
    told = {'title': say('Title'), 'text': say('Text'), 'rows': [step]}
    self.assertEqual(cleaned({'steps': told})['steps']['rows'], [STEP])

  def test_a_file_that_is_not_one(self):
    def without(value, *path):
      """The same but for one spot of it."""
      life = copy.deepcopy(LIFE)
      *way, last = path
      spot = life
      for key in way:
        spot = spot[key]
      if value is None:
        del spot[last]
      else:
        spot[last] = value
      return life

    danish = {lang: 'Hello' for lang in i18n.LANGUAGES if lang != 'da'}
    for life in (
      without(danish, 'nudge'),
      without(say('Hello') | {'da': ' '}, 'nudge'),
      without(say('Hello') | {'fr': 'Bonjour'}, 'nudge'),
      without('Hello', 'nudge'),
      without(say('Hello' * 200), 'nudge'),
      without('somebody', 'face'),
      without(None, 'academy', 'place'),
      without(None, 'steps', 'rows', 0, 'says'),
      without([9], 'steps', 'rows', 1, 'rows'),
      without('soon', 'steps', 'rows', 1, 'at'),
      without('a b', 'steps', 'rows', 2, 'to'),
      without('seed', 'trips', '2022-08-01', 'pictures', 0),
      without('javascript:alert(1)', 'news', 'rows', 0, 'link'),
      without('http://example.org/1', 'news', 'rows', 0, 'link'),
      without('https://example.org/"onclick="', 'shop', 'link'),
      without('call me', 'shop', 'phone'),
      without({}, 'shop', 'bill'),
      without(9, 'news', 'titles', 0, 'id'),
    ):
      if life['trips']['2022-08-01']['pictures'] == ['seed']:
        cleaned(life)  # as good as the other one, until it is gone
        pictures = {name: one for name, one in PICTURES.items() if name != 'seed'}
      else:
        pictures = PICTURES
      with self.assertRaises(ValueError):
        cleaned(life, pictures)

  def test_its_pictures(self):
    for kind, name in (('JPEG', 'jpg'), ('PNG', 'png'), ('WEBP', 'webp')):
      size, data = road_life.clean_picture(picture(kind, 30, 20))
      self.assertEqual(size, {'width': 30, 'height': 20, 'kind': name})
      self.assertEqual(Image.open(io.BytesIO(data)).format, kind)
      self.assertEqual(road_life.kind_of(data), name)
    text = base64.b64encode(b'<svg>').decode()
    big = base64.b64encode(drawing() + bytes(road_life.PICTURE_BYTES)).decode()
    for wrong in ({'data': text}, {'data': 'not base64'}, {'data': big}, {'width': 0}):
      with self.assertRaises(ValueError):
        road_life.clean_picture(picture() | wrong)

  def test_they_come_after_the_photos(self):
    photos = [photo('2020-01-05 09:05'), photo('2020-01-05 09:06')]
    _runs, _rides, rest, jpegs = clean(RUNS, RIDES, photos=photos, life=LIFE, pictures=PICTURES)
    self.assertEqual(len(rest['photos']), 2)
    self.assertEqual(
      {name: (one['index'], one['kind']) for name, one in rest['pictures'].items()},
      {'face': (2, 'webp'), 'glass': (3, 'webp'), 'seed': (4, 'png'), 'print': (5, 'jpg')},
    )
    self.assertEqual(jpegs[5], base64.b64decode(PICTURES['print']['data']))
    self.assertEqual(rest['life'], LIFE)
    # The page did well without them.
    _runs, _rides, rest, _jpegs = clean(RUNS, RIDES)
    self.assertEqual((rest['pictures'], rest['life']), ({}, {}))
    self.assertEqual(road_life.tell(rest | {'runs': RUNS, 'rides': RIDES}, NEW_YEAR), {})


class PageTest(unittest.TestCase):
  def test_one_language(self):
    for lang in i18n.LANGUAGES:
      life = tell(lang=lang)
      self.assertEqual(life['nudge'], 'Go out-' + lang)
      self.assertEqual(life['says'], {'climb': 'Up-' + lang})
      self.assertEqual(life['shop']['bill'], [{'what': 'A word-' + lang, 'price': 'free-' + lang}])

  def test_a_toast_and_then_a_line_a_day(self):
    toast = tell(today=NEW_YEAR)
    self.assertEqual((toast['new_year'], toast['today']['year']), (2027, 2027))
    self.assertEqual(toast['today']['kicker'], 'To 2027-en')
    self.assertEqual(tell(today=date(2027, 1, 7))['today'], toast['today'])
    # Every line has its turn.
    said = [tell(today=date(2027, 1, day)) for day in (8, 9, 10, 11)]
    self.assertEqual([one['new_year'] for one in said], [None] * 4)
    lines = [one['today']['text'] for one in said]
    self.assertEqual(sorted(lines[:3]), ['Line 0-en', 'Line 1-en', 'Line 2-en'])
    self.assertEqual(lines[3], lines[0])
    self.assertEqual(said[0]['today']['day'], date(2027, 1, 8))
    # A line in the holidays too when there is no toast, and nothing with neither.
    rest = {key: value for key, value in LIFE.items() if key != 'wish'}
    self.assertIn('text', tell(rest)['today'])
    del rest['lines']
    self.assertIsNone(tell(rest)['today'])

  def test_the_steps(self):
    first, second, third, last = tell()['steps']['rows']
    # The numbers of what each is about, and only what is known.
    self.assertEqual(second['text'], '42 km, 700 up, 3:30:00, {other}-en')
    self.assertEqual(third['text'], '153 km-en')
    self.assertEqual([one['row'] and one['row']['id'] for one in (first, second)], [None, 2])
    self.assertEqual(first['days'], (date(2019, 5, 5), date(2019, 5, 5)))
    self.assertEqual(third['days'], (date(2022, 8, 1), date(2023, 8, 1)))
    self.assertIsNone(last['days'])
    # Everything up to then, and all of it for the one that goes on.
    so_far = [round(one['so_far']) for one in (first, second, third, last)]
    self.assertEqual(so_far, [0, 47, 200, 200])
    self.assertEqual([one['day'] and one['day'].year for one in (first, last)], [2019, None])
    self.assertEqual([round(one['size'], 2) for one in (first, second, last)], [0, 0.33, 1])

  def test_the_wall_and_the_papers(self):
    life = tell()
    off, lost = life['wall']['posts']
    self.assertEqual((off['day'], off['clock']), (date(2022, 8, 1), time(6, 11)))
    self.assertNotIn('day', lost)
    self.assertEqual(life['news']['rows'][0]['day'], date(2022, 8, 1))
    self.assertEqual([one['row']['id'] for one in life['news']['titles']], [2])
    # A run that isn't there any more.
    data = file()
    data['runs'] = data['runs'][:1]
    self.assertEqual(road_life.tell(data, NEW_YEAR)['news']['titles'], [])

  def test_what_goes_in_a_text(self):
    self.assertEqual(road_life.fill('{km} of {km}, {up} {it}', km=5, up='6'), '5 of 5, 6 {it}')
    self.assertEqual(road_life.fill('{0} {} {km!r}', km=5), '{0} {} {km!r}')


class StoryTest(unittest.TestCase):
  def story(self, which, life=LIFE, today=NEW_YEAR, lang='en'):
    """(the story, the words that it is drawn with)."""
    name = {'today': 'toast' if today == NEW_YEAR else 'line'}.get(which, which) + '_story'
    with mock.patch.object(i18n, 'get_lang', return_value=lang):
      story = road_jokes.tell(which, file(life), RIDER, None, tell(life, today, lang))
      if not story:
        return None, None
      with mock.patch.object(road_life_story, name) as draw:
        story.draw(list(story.pictures), brand='Example Club', link='example.org/page')
    return story, draw.call_args.kwargs

  def test_today(self):
    story, said = self.story('today')
    self.assertEqual(story.pictures, ['glass'])
    self.assertEqual((story.title, story.more), ('One-en Two-en Three-en', 2027))
    self.assertEqual(
      said,
      {
        'figure': 'glass',
        'label': 'To 2027-en',
        'title': ['One-en', 'Two-en', 'Three-en'],
        'says': 'Drink-en',
        'year': 2027,
        'cheers': 'Cheers-en',
        'name': 'Anna Example',
        'line': 'Owner-en',
        'brand': 'Example Club',
        'link': 'example.org/page',
      },
    )
    short = LIFE | {'wish': LIFE['wish'] | {'short': say('In short')}}
    self.assertEqual(self.story('today', short)[1]['says'], 'In short-en')
    # Another one every day.
    story, said = self.story('today', today=ANY_DAY)
    self.assertEqual(story.pictures, ['seed'])
    # It is drawn again for another day, and for another line.
    others = LIFE | {'lines': [dict(LIFE['lines'][0], text=say('Another line'))]}
    more = [
      self.story('today', life, day)[0].more
      for life, day in ((LIFE, ANY_DAY), (LIFE, date(2027, 3, 4)), (others, ANY_DAY))
    ]
    self.assertEqual((story.more, len(set(more))), (more[0], 3))
    self.assertEqual((said['text'], said['day']), (story.title, '1 March 2027'))
    self.assertNotEqual(self.story('today', today=date(2027, 3, 2))[0].title, story.title)
    # Whoever owns nothing.
    rest = {key: value for key, value in LIFE.items() if key != 'academy'}
    self.assertIsNone(self.story('today', rest)[1]['line'])

  def test_steps(self):
    story, said = self.story('steps')
    self.assertEqual(said['title'], ['How it all', 'began-en'])
    self.assertEqual(said['signs'], ['2019', '2021', '2023', 'Now-en'])
    self.assertEqual(said['figures'], ['seed'] * 4)
    self.assertEqual(said['says'], 'Look-en')
    others = LIFE | {'steps': LIFE['steps'] | {'says': say('Look again')}}
    self.assertNotEqual(self.story('steps', others)[0].more, story.more)
    # The first one, the last one and some of those in between.
    rows = [dict(STEP, at='%d-01-01' % (2000 + n)) for n in range(14)]
    long = LIFE | {'steps': LIFE['steps'] | {'rows': rows}}
    story, said = self.story('steps', long)
    self.assertEqual(said['signs'], ['2000', '2003', '2005', '2008', '2010', '2013'])
    self.assertEqual(len(story.pictures), len(road_life_story.PLACES))
    short = LIFE | {'steps': LIFE['steps'] | {'rows': rows[:1]}}
    self.assertEqual(self.story('steps', short), (None, None))
    self.assertEqual(road_jokes.in_two('Evolution'), ['Evolution'])

  def test_news(self):
    story, said = self.story('news')
    self.assertEqual(story.pictures, ['print', 'print', None, 'print', 'face'])
    self.assertEqual(said['lead'], ('print', 'Headline 1-en', 'The Example, 1 August 2022'))
    self.assertEqual([title for _photo, title, _source in said['others']][0], 'Headline 2-en')
    self.assertEqual(said['others'][1][0], None)
    self.assertEqual(len(said['others']), 3)
    self.assertEqual(said['strip'], ['Example Club', 'In the news-en', '2022'])
    self.assertEqual(said['face'], 'face')

  def test_only_what_there_is_to_tell(self):
    told = lambda life, today: [
      which
      for which in road_jokes.tell_all(
        file(life), RIDER, lambda: (None, [], None), tell(life, today)
      )
      if which in road_jokes.WORDS
    ]
    self.assertEqual(told(LIFE, ANY_DAY), ['today', 'steps', 'news'])
    self.assertEqual(told({}, NEW_YEAR), [])
    self.assertEqual(told({'wish': LIFE['wish']}, NEW_YEAR), ['today'])
    self.assertEqual(told({'wish': LIFE['wish']}, ANY_DAY), [])

  def test_every_one_of_them(self):
    """Drawn, with little in it and with as much as there is room for."""
    much = 'A very long word and then another one of them, over and over. ' * 3
    wide = {name: base64.b64decode(one['data']) for name, one in PICTURES.items()}
    wide['seed'] = drawing('WEBP', (400, 90))
    full = copy.deepcopy(LIFE)
    full['academy']['line'] = full['lines'][0]['text'] = say(much)
    full['wish'].update(title=[say(much[:40])], short=say(much), kicker=say(much), end=say(much))
    full['steps'].update(title=say(much[:60]), text=say(much[:90]), says=say(much))
    full['steps']['rows'] = [dict(STEP, at='%d-01-01' % (2000 + n)) for n in range(14)]
    for row in full['news']['rows']:
      row['title'] = say(much)
    few = copy.deepcopy(LIFE)
    del few['academy'], few['face'], few['steps']['says']
    few['steps']['rows'] = few['steps']['rows'][:2]
    few['news']['rows'] = [{**few['news']['rows'][2]}]
    for life in (LIFE, full, few):
      for which, today in (
        ('today', NEW_YEAR),
        ('today', date(2027, 1, 9)),
        ('steps', ANY_DAY),
        ('news', ANY_DAY),
      ):
        with mock.patch.object(i18n, 'get_lang', return_value='el'):
          story = road_jokes.tell(which, file(life), RIDER, None, tell(life, today, 'el'))
          photos = [name and wide[name] for name in story.pictures]
          drawn = story.draw(photos, brand='Example Club', link='example.org/some-page')
        shown = Image.open(io.BytesIO(drawn))
        self.assertEqual((shown.format, shown.size), ('JPEG', (1080, 1920)), which)
        self.assertLess(len(drawn), 1000 * 1000, which)  # what the datastore takes


if __name__ == '__main__':
  unittest.main()
