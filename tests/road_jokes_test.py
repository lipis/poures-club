from datetime import date
import io
import os
import sys
from types import SimpleNamespace
import unittest
from unittest import mock

MAIN = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'main')
sys.path.insert(0, MAIN)

from PIL import Image

from road_test import HILL, SEA, clean, ride, trip
from my_runs_test import line, run

import garmin_club
import greek
import i18n
import road
import road_jokes
import road_story
from my_runs import encode

# Whoever they are, they run in the middle of the sea.
RIDER = SimpleNamespace(name='Anna Example', nickname='')
FRIEND = SimpleNamespace(name='Zed Example', nickname='Zed')
THERE = [['Αρχή', 'Start'], ['Μέση', 'Middle'], ['Τέλος', 'End']]
BACK = [THERE[2], ['Αλλού', 'Elsewhere'], THERE[0]]


def journey(id, first, names, north=0.01):
  """A trip of two days, one after the other."""
  one = trip(id, first, days=2, names=names, north=north)
  for n, day in enumerate(one['days']):
    for key in ('at', 'end'):
      when = '%s-%02d' % (first[:7], int(first[8:]) + n)
      day[key] = when + day[key][10:]
  return one


def on_wheels(id, day, **more):
  """The ride of such a trip."""
  route = line(41, SEA, 0.02, 0.01)
  return ride(id, day, 201000, up=900, kcal=6000, path=encode(route), **more)


def file(runs, rides=(), **more):
  runs, rides, rest, _ = clean(runs, rides, **more)
  return dict(rest, runs=runs, rides=rides)


def everything(*more_rides):
  """A file with something to tell for every story."""
  days = ('2025-06-07', '2025-06-08', '2025-06-09')  # the last one is a Monday
  tops = [('North', 300), ('Νότος', 900), ('West', 1200)]
  mountains = [
    run(n, day, 9000, up=1100, heights=[[0, 50], [900, top], [2000, 80]], name=name)
    for n, (day, (name, top)) in enumerate(
      zip(days, [('Big Race %s day %d' % (name, n), top) for n, (name, top) in enumerate(tops)])
    )
  ]
  runs = [
    *mountains,
    run(10, '2025-01-05', 10000, pace=300, up=600000, kcal=800),
    run(11, '2025-02-05', 10000, pace=300),
    run(12, '2025-03-05', 10000, pace=300),
  ]
  rides = [
    on_wheels(20, '2024-08-01'),
    on_wheels(21, '2025-08-01'),
    on_wheels(22, '2025-08-03'),
    ride(23, '2025-04-01', 303000),
    ride(24, '2025-04-20', 0, s=7200, path=''),
    *more_rides,
  ]
  trips = [
    journey(20, '2024-08-01', THERE),
    journey(21, '2025-08-01', THERE),
    journey(22, '2025-08-03', BACK),
  ]
  return file(runs, rides, trips=trips)


def up_there(day='2024-08-03', **more):
  """A ride up a mountain from where the first journey ended, on the day after it."""
  end = line(41, SEA, 0.02, 0.01)[-1]
  mountain = dict(up=1200, name='Βουνό', path=encode(line(9, end, 0.01, 0.01)))
  return ride(30, day, 40000, **mountain | more)


# What the other one ran: slower, faster and side by side.
OTHERS = [
  run(1, '2025-01-05', 10000, pace=330),
  run(2, '2025-02-05', 10000, pace=280),
  run(3, '2025-03-05', 10000, pace=302),
]


def friend(rows=OTHERS):
  return lambda: (FRIEND, rows, date(2025, 12, 31))


class JokesTest(unittest.TestCase):
  def said(self, which, data, others=OTHERS, lang='en'):
    """The words and the numbers that a story is drawn with, and the story."""
    names = {'days': 'days', 'climb': 'climb', 'long': 'card', 'together': 'ring', 'crazy': 'bill'}
    with mock.patch.object(i18n, 'get_lang', return_value=lang):
      story = road_jokes.tell(which, data, RIDER, friend(others), {})
      if not story:
        return None, None
      for name in {names[which]} if which in names else {'passport', 'board'}:
        patch = mock.patch.object(road_story, name + '_story')
        patch.start()
        self.addCleanup(patch.stop)
      story.draw([None] * len(story.who), brand='', link='')
      drawn = [getattr(road_story, name + '_story') for name in names.values()]
      drawn += [road_story.passport_story, road_story.board_story]
      [call] = [one for one in drawn if isinstance(one, mock.Mock) and one.called]
      return call.call_args.kwargs, story

  def test_only_what_there_is_to_tell(self):
    told = lambda data, others=OTHERS: road_jokes.tell_all(data, RIDER, friend(others), {})
    with mock.patch.object(i18n, 'get_lang', return_value='en'):
      self.assertEqual(list(told(file([run(1, '2025-06-01', 5000)]))), ['crazy'])
      data = everything()
      found = told(data)
      self.assertEqual(
        list(found), ['climb', 'days', 'long', 'together', 'crazy', '2025-08-01', '2024-08-01']
      )
      # The way there and the way back are one, wherever on the page it is asked.
      spots = {which: story.spots for which, story in found.items()}
      self.assertEqual(spots['days'], ['days'])
      self.assertEqual(spots['2025-08-01'], ['trip-2025-08-01', 'trip-2025-08-03'])
      self.assertEqual(spots['2024-08-01'], ['trip-2024-08-01'])
      for which, story in found.items():
        self.assertEqual(road_jokes.tell(which, data, RIDER, friend(), {}).title, story.title)
      for which in ('2025-08-03', '2020-01-01', 'nothing', 'today', 'steps', 'news'):
        self.assertIsNone(road_jokes.tell(which, data, RIDER, friend(), {}))
      self.assertNotIn('together', told(data, []))

  def test_the_days_in_a_row(self):
    data = everything()
    said, story = self.said('days', data)
    self.assertEqual(said['kicker'], 'Big Race')
    self.assertEqual(said['title'], ['3 days', '3 mountains', '2 legs'])
    # From Saturday to Monday, and in the letters of the reader.
    self.assertEqual(said['joke'], 'Others go to the beach.')
    self.assertEqual([one['name'] for one in said['mountains']], ['North', 'Notos', 'West'])
    self.assertEqual(
      said['mountains'][1],
      said['mountains'][1]
      | {
        'top': '900 m',
        'facts': ['Sunday', '9 km · 0:45', '+1,100 m'],
        'road': [[0, 50], [900, 900], [2000, 80]],
      },
    )
    self.assertEqual(said['total'], '27 km, 3,300 metres of climbing, 2:15 hours')
    self.assertEqual(story.title, '3 days, 3 mountains')
    said, _ = self.said('days', data, lang='el')
    self.assertEqual(said['mountains'][1]['name'], 'Νότος')
    self.assertEqual(said['mountains'][1]['facts'][0], 'Κυριακή')

    # In the middle of a week nobody goes to the beach.
    up = dict(up=road.STEEP, heights=HILL)
    data = file([run(n, '2025-06-1%d' % n, 5000, **up) for n in range(0, 3)])
    said, _ = self.said('days', data)
    self.assertEqual(said['joke'], 'One after the other.')
    self.assertEqual(said['kicker'], 'On the mountain')

  def test_past_the_space_station(self):
    said, story = self.said('climb', everything())
    self.assertEqual(said['title'][0], '603 km')
    self.assertAlmostEqual(said['up'], 603.3)
    self.assertEqual(said['line'], '6 runs, one on top of the other')
    self.assertEqual(story.title, '603,300 metres of climbing on foot')
    # Not yet, or only just.
    for up in (900, road.STATION * 1000 + 10):
      self.assertEqual(self.said('climb', file([run(1, '2025-06-01', 5000, up=up)])), (None, None))

  def test_a_passport(self):
    said, story = self.said('2024-08-01', everything())
    self.assertEqual(said['title'], ['Start –', 'End', '201 km'])
    self.assertEqual(story.title, 'Start – End')
    self.assertEqual(story.who, [RIDER])
    self.assertEqual((said['name'], said['signed']), ('Anna Example', 'Anna'))
    fields = {label: value for row in said['fields'] for label, value in row}
    self.assertEqual(fields['Fuel'], '37 potatoes')
    self.assertEqual(fields['In the saddle'], '8 hours')
    self.assertEqual(
      said['code'], ['P<POTATO<<START<<END', '201KM<<2DAYS<<900M<UP<<240801<<240802']
    )
    self.assertEqual(
      said['stops'], [('Middle', '1 Aug 24', '100 km'), ('End', '2 Aug 24', '101 km')]
    )
    self.assertEqual(len(said['routes']), 2)
    # A mountain on the day after.
    self.assertIsNone(said['after'])
    said, _ = self.said('2024-08-01', everything(up_there()))
    self.assertEqual(said['after'], ('Vouno', '3 Aug 24', 'Rest day', '40 km', '+1,200 m'))
    # What a machine reads is the same for everybody.
    greeks, _ = self.said('2024-08-01', everything(), lang='el')
    self.assertEqual(greeks['title'][:2], ['Αρχή –', 'Τέλος'])
    self.assertEqual(greeks['code'], said['code'])

  def test_a_board(self):
    said, story = self.said('2025-08-01', everything())
    self.assertEqual(said['title'], ['402 km', 'to end up', 'where it began'])
    self.assertEqual(story.title, '402 km to end up where it began')
    self.assertEqual(said['start'], 'Start')
    self.assertEqual(
      [(stop, far) for stop, far, _side in said['days']],
      [('Middle', '100 km'), ('End', '101 km'), ('Elsewhere', '100 km'), ('Start', '101 km')],
    )
    self.assertEqual((len(said['routes']), len(said['land'])), (4, 2))
    self.assertEqual(story.who, ())

  def test_a_coffee(self):
    said, _ = self.said('long', everything())
    self.assertEqual(said['title'], ['303 km', 'for one', 'coffee'])
    self.assertEqual(said['rule'], '5 rides over 200 km and the coffee is on us')
    self.assertIsNone(said['status'])
    [(route, far, when)] = said['rides']
    self.assertEqual((far, when), ('303', '1 Apr 25'))
    self.assertGreater(len(route[0]), 1)
    # There is always a place left for one more, and for the coffee.
    self.assertEqual([road_story.places(n) for n in (1, 4, 5, 6, 7, 8, 9)], [6, 6, 6, 9, 9, 9, 12])
    data = file(
      [run(9, '2025-01-01', 5000)],
      [ride(n, '2025-0%d-01' % n, n * 100000) for n in (2, 3, 4, 6)],
    )
    said, _ = self.said('long', data)
    self.assertEqual(said['status'], ('Super Randonneur', '2025'))
    self.assertEqual([far for _route, far, _when in said['rides']], ['200', '300', '400', '600'])

  def test_the_ring(self):
    data = everything()
    said, story = self.said('together', data)
    # One each. Side by side there was no round.
    self.assertEqual(said['title'], ['2 rounds', '2 corners', 'no winner'])
    self.assertEqual((said['score'], said['after']), ((1, 1), 3))
    self.assertEqual(said['dare'], 'The next round decides it.')
    time = garmin_club.format_time
    self.assertEqual(
      said['rounds'],
      [(time(3000), '5 Feb 25', time(2800), 1), (time(3000), '5 Jan 25', time(3300), 0)],
    )
    self.assertEqual([name for name, _photo in said['two']], ['Anna', 'Zed'])
    self.assertEqual((story.who, story.more), ([RIDER, FRIEND], '2025-12-31'))
    self.assertEqual(story.title, 'Anna – Zed, 1–1')
    # Whoever is behind is the one to dare.
    for pace, score, name in ((330, (2, 0), 'Zed'), (280, (0, 2), 'Anna')):
      both = [run(n, day, 10000, pace=pace) for n, day in enumerate(('2025-01-05', '2025-02-05'))]
      said, _ = self.said('together', data, both)
      self.assertEqual((said['title'][2], said['score']), ('1 winner', score))
      self.assertEqual(said['dare'], 'Next round? Whenever %s dares.' % name)
      self.assertEqual(self.said('together', data, [both[0], OTHERS[2]]), (None, None))

  def test_the_bill(self):
    said, _ = self.said('crazy', everything())
    self.assertEqual(said['heading'][1], '1 Aug 24 – 3 Aug 25')
    self.assertEqual(
      said['rows'],
      [
        ('6', 'runs', '57 km'),
        ('5', 'rides', '906 km'),
        ('68', 'Everests', '606,000 m'),
        ('1', 'rides to nowhere', '2 hours'),
        ('7', 'days of running', '27 km'),
        ('3', 'days in a row', 'no rest'),
      ],
    )
    self.assertEqual(said['total'], ('Total', '117 potatoes'))
    self.assertEqual(len(said['bars']), 7)
    self.assertTrue(all(len(note) == 2 for note in said['notes']))
    # A run on every day that there is.
    days = [
      date.fromordinal(n) for n in range(date(2024, 1, 1).toordinal(), date(2025, 1, 1).toordinal())
    ]
    data = file([run(n, day.isoformat(), 5000) for n, day in enumerate(days)])
    said, _ = self.said('crazy', data)
    self.assertEqual(said['rows'][-1], ('366', 'days of the year', 'all'))
    self.assertNotIn('rides', [what for _many, what, _much in said['rows']])

  def test_names_in_other_letters(self):
    for lang, name, shown in (
      ('el', 'Νότος', 'Νότος'),
      ('en', 'Νότος', 'Notos'),
      ('es', 'Άνω Κορφή 2', 'Ano Korfi 2'),
      ('da', 'North Top', 'North Top'),
      ('ru', 'Νότος', 'Notos'),
    ):
      self.assertEqual(greek.shown(name, lang), shown)


class PicturesTest(unittest.TestCase):
  def test_every_one_of_them(self):
    """Each in one of the languages, with and without the photos."""
    data, face = everything(up_there()), io.BytesIO()
    Image.new('RGB', (60, 60), (240, 62, 62)).save(face, 'JPEG')
    which = ['climb', 'days', 'long', 'together', 'crazy', '2025-08-01', '2024-08-01']
    for n, one in enumerate(which):
      with mock.patch.object(i18n, 'get_lang', return_value=i18n.LANGUAGES[n % 4]):
        story = road_jokes.tell(one, data, RIDER, friend(), {})
        photos = [face.getvalue() if n % 2 else None for _ in story.who]
        drawn = story.draw(photos, brand='Example Club', link='example.org/some-page')
      picture = Image.open(io.BytesIO(drawn))
      self.assertEqual((picture.format, picture.size), ('JPEG', (1080, 1920)), one)
      self.assertLess(len(drawn), 1000 * 1000, one)  # what the datastore takes

  def test_the_one_for_the_fans(self):
    """With names of any length, and without a route or a photo."""
    face = io.BytesIO()
    Image.new('RGB', (60, 60), (240, 62, 62)).save(face, 'JPEG')
    for name, routes, photo in (
      ('Bo', [], None),
      ('Maximilianos-Alexandros Example', [line(41, SEA, 0.02, 0.01)], face.getvalue()),
    ):
      drawn = road_story.fans_story(
        [(routes, (255, 146, 43), 1)],
        [36, 18, 37, 19],
        (20, 60, 50),
        name=name,
        line='1 run, 2 rides',
        title=['12,345,678 km', 'fue el calentamiento'],
        ready='Get ready for',
        year=2027,
        first=name.split()[0],
        party=bool(photo),
        photo=photo,
        brand='Example Club',
        link='example.org/some-page',
      )
      picture = Image.open(io.BytesIO(drawn))
      self.assertEqual((picture.format, picture.size), ('JPEG', (1080, 1920)), name)
      self.assertLess(len(drawn), 1000 * 1000, name)


if __name__ == '__main__':
  unittest.main()
