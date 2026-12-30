import copy
from datetime import date
from datetime import datetime
from datetime import timedelta
import os
import sys
import unittest
from unittest import mock

MAIN = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'main')
sys.path.insert(0, MAIN)

from my_runs_test import run
import road_life_test as made_up
from road_test import clean, photo, ride, trip

import i18n
import road
import road_life
import road_own

TODAY = date(2027, 3, 1)
DAY = timedelta(days=1)


def keys(asked):
  return [one['key'] for one in asked]


class QuestionsTest(unittest.TestCase):
  def setUp(self):
    i18n.get_lang, before = lambda: 'en', i18n.get_lang
    self.addCleanup(setattr, i18n, 'get_lang', before)

  def file(self, **more):
    """That of road_life_test.py, with a trip that has its tale."""
    data = {'life': made_up.LIFE, 'pictures': made_up.PICTURES, 'trips': [trip(3, '2022-08-01')]}
    runs, rides, rest, _jpegs = clean(made_up.RUNS, made_up.RIDES, **(data | more))
    return dict(rest, runs=runs, rides=rides)

  def test_what_there_is_to_ask(self):
    asked = road_own.asks(self.file(), {}, TODAY)
    self.assertEqual(
      [(one['kind'], one['key'], one['title']) for one in asked],
      [
        # The shop, and then the steps with a run or a ride, the latest first.
        ('photo', 'shop', 'Example Sports'),
        ('words', 'says-crazy', 'The craziest'),
        ('photo', 'day-2022-08-01', 'Title-en'),
        ('words', 'says-steps', 'How it all began-en'),
        ('photo', 'day-2021-05-02', 'Title-en'),
        ('words', 'says-trip-2022-08-01', 'Far away-en'),
        ('words', 'says-shop', 'Example Sports'),
        ('words', 'line', 'Line of the day'),
      ],
    )
    shop, crazy, far, steps, one, *_rest = asked
    self.assertEqual(shop['text'], 'Do you have a photo of the shop, with you in it?')
    self.assertEqual((one['day'], one['row']['id']), (date(2021, 5, 2), 2))
    self.assertEqual((far['on_wheels'], one['on_wheels']), (True, False))
    self.assertEqual(one['hint'], 'Search for “2 May 2021” in Google Photos.')
    # That one takes more than a day.
    self.assertEqual(far['hint'], 'Search for “August 2023” in Google Photos.')
    # The line that is there now, if there is one.
    self.assertEqual((steps['now'], crazy['now']), ('Look-en', None))
    self.assertTrue(all(road_own.takes_photo(key) for key in ('shop', 'day-2021-05-02')))
    for one in asked:
      self.assertTrue(road_own.KEY.fullmatch(one['key']), one['key'])
      self.assertEqual(road_own.takes_photo(one['key']), one['kind'] == 'photo')
      self.assertEqual(road_own.takes_line(one['key']), one['kind'] == 'words')
    for key in ('', 'shops', 'day-', 'day-2021-13-02', 'days', 'says-', 'says-other', 'climb'):
      self.assertFalse(road_own.takes_photo(key) or road_own.takes_line(key), key)

  def test_a_file_without_words(self):
    runs = [run(1, '2020-01-05', 42300), run(2, '2027-02-20', 21080), run(3, '2027-02-21', 9000)]
    rides = [ride(4, '2023-08-01', 303000), ride(5, '2027-02-25', 99000)]
    rides.append(ride(6, '2019-05-05', 210000))
    runs, rides, rest, _jpegs = clean(runs, rides, trips=[trip(4, '2023-08-01')])
    data = dict(rest, runs=runs, rides=rides)
    asked = road_own.asks(data, {}, TODAY)
    self.assertEqual(
      keys(asked),
      ['day-2027-02-20', 'says-long', 'day-2023-08-01', 'says-marathons', 'says-crazy'],
    )
    # What is news has the name that they gave it, and another question.
    self.assertEqual((asked[0]['title'], asked[0]['text']), ('Run 2', 'Did you take any pictures?'))
    self.assertEqual(asked[2]['text'], 'Do you have a photo from back then?')
    self.assertEqual(road_own.asks(data, {}, date(2028, 1, 1))[0]['key'], 'day-2023-08-01')
    # A mountain is a big day too, and one without a name says how far it was.
    runs[2].update(up=road.STEEP, name='')
    asked = road_own.asks(data, {}, TODAY)
    self.assertEqual((asked[0]['key'], asked[0]['title']), ('day-2027-02-21', '9 km'))

  def test_the_news_that_is_a_step_already(self):
    data = dict(self.file(trips=[]), rides=[])
    asked = road_own.asks(data, {}, date(2021, 5, 20))
    self.assertEqual(asked[0]['key'], 'day-2021-05-02')
    self.assertEqual(asked[0]['title'], 'Title-en')
    self.assertEqual(asked[0]['text'], 'Did you take any pictures?')

  def test_a_day_with_a_photo(self):
    for at in ('2022-08-01 05:00', '2023-01-01 12:00', '2023-08-01 23:00'):
      asked = keys(road_own.asks(self.file(photos=[photo(at)]), {}, TODAY))
      self.assertNotIn('day-2022-08-01', asked)
      self.assertIn('day-2021-05-02', asked)
      self.assertIn('shop', asked)
    # One that nobody knows the day of has answered its question.
    own = {'photos': [{'id': 'a', 'at': '', 'for': 'shop'}, {'id': 'b', 'at': '', 'for': ''}]}
    asked = keys(road_own.asks(road_own.put_together(self.file(), own), own, TODAY))
    self.assertNotIn('shop', asked)
    self.assertIn('day-2021-05-02', asked)

  def test_never_more_than_one_a_day(self):
    data, own, today, asked = self.file(), {}, TODAY, []
    one = lambda: road_own.due(road_own.asks(data, own, today), own, today)
    while one():
      asked.append(one()['key'])
      own = road_own.put_off(own, one()['key'], today)
      self.assertIsNone(one())
      self.assertTrue(road_own.is_over(own, today))
      today += DAY
      self.assertFalse(road_own.is_over(own, today))
    # In turns, until there are no more, and then they have some peace.
    self.assertEqual(asked[:4], ['shop', 'says-crazy', 'day-2022-08-01', 'says-steps'])
    self.assertEqual(len(asked), len(set(asked)))
    self.assertEqual(sorted(asked), sorted(keys(road_own.asks(data, {}, TODAY))))
    today = TODAY + road_own.REST - DAY
    self.assertIsNone(one())
    today += DAY
    self.assertEqual(one()['key'], 'shop')
    # The second time it comes back a lot later.
    again = road_own.put_off(own, 'shop', today)
    for rest, comes in ((road_own.REST, False), (4 * road_own.REST, True)):
      self.assertEqual(bool(road_own.due([{'key': 'shop'}], again, today + rest)), comes)

  def test_what_they_gave_today(self):
    given = lambda own, today=TODAY: road_own.given(own, today)
    self.assertIsNone(given({}))
    own = road_own.say({}, 'says-climb', 'Up', TODAY, 'a')
    self.assertEqual(given(own)['text'], 'Up')
    self.assertIsNone(given(own, TODAY + DAY))
    self.assertIsNone(given(road_own.take_back(own, 'climb')))
    own = road_own.say(own, 'line', 'Go', TODAY, 'b')
    self.assertEqual(given(own)['text'], 'Go')
    self.assertIsNone(given(road_own.take_back(own, 'b')))
    own = road_own.add_photo(own, {'id': 'one'})
    self.assertEqual(given(own)['text'], 'Go')
    own = road_own.answered(own, TODAY, 'photo', 'photo-one')
    self.assertEqual(given(own), {'id': 'one'})
    self.assertFalse(road_own.is_put_off(own, TODAY))
    # Later gives nothing, and is over the next day too.
    own = road_own.put_off(own, 'shop', TODAY + DAY)
    for day, later in ((TODAY, False), (TODAY + DAY, True), (TODAY + 2 * DAY, False)):
      self.assertIsNone(given(own, day))
      self.assertEqual(road_own.is_put_off(own, day), later)

  def test_after_a_photo_comes_a_line(self):
    data = self.file()
    own = road_own.add_photo({}, {'id': 'a', 'at': '', 'for': 'shop'})
    own = road_own.answered(own, TODAY, 'photo', 'photo-a')
    asked = road_own.asks(road_own.put_together(data, own), own, TODAY + DAY)
    self.assertEqual(keys(asked)[:2], ['says-crazy', 'day-2022-08-01'])
    own = road_own.say(own, 'says-crazy', 'Sleep', TODAY + DAY, 'b')
    asked = road_own.asks(road_own.put_together(data, own), own, TODAY + 2 * DAY)
    self.assertEqual(keys(asked)[:2], ['day-2022-08-01', 'says-steps'])

  def test_whatever_else_there_is_to_ask(self):
    others = [{'key': 'face'}, {'key': 'phone'}]
    own = road_own.put_off({}, 'face', TODAY)
    self.assertIsNone(road_own.due(others, own, TODAY))
    self.assertEqual(road_own.due(others, own, TODAY + DAY), {'key': 'phone'})
    self.assertIsNone(road_own.due(others[:1], own, TODAY + DAY))
    self.assertIsNone(road_own.due(others, road_own.answered({}, TODAY), TODAY))

  def test_one_more_line_every_now_and_then(self):
    data = self.file()
    is_asked = lambda own, today: 'line' in keys(road_own.asks(data, own, today))
    self.assertTrue(is_asked({}, TODAY))
    own = road_own.say({}, 'line', 'Off we go', TODAY, 'a')
    self.assertFalse(is_asked(own, TODAY + DAY))
    self.assertTrue(is_asked(own, TODAY + road_own.REST))
    self.assertFalse(is_asked({}, made_up.NEW_YEAR))  # the toast is there
    data['life'] = {key: value for key, value in data['life'].items() if key != 'lines'}
    self.assertFalse(is_asked({}, TODAY))


class OnThePageTest(unittest.TestCase):
  def setUp(self):
    self.data = made_up.file()
    self.data['trips'] = []

  def told(self, own, today=TODAY):
    with mock.patch.object(i18n, 'get_lang', lambda: 'en'):
      return road_life.tell(road_own.put_together(self.data, own), today)

  def test_their_lines(self):
    own, before = {}, copy.deepcopy(self.data)
    for key in ('climb', 'crazy', 'steps', 'shop', 'trip-2022-08-01'):
      own = road_own.say(own, 'says-' + key, 'My ' + key, TODAY, 'x')
      self.assertEqual(own['last'], {'day': str(TODAY), 'kind': 'words', 'spot': key})
    life = self.told(own)
    self.assertEqual(life['says'], {'climb': 'My climb', 'crazy': 'My crazy'})
    self.assertEqual(life['steps']['says'], 'My steps')
    self.assertEqual(life['steps']['title'], 'How it all began-en')
    self.assertEqual(life['shop']['says'], ['My shop'])
    self.assertEqual(life['trips']['2022-08-01']['says'], 'My trip-2022-08-01')
    self.assertEqual(life['trips']['2022-08-01']['title'], 'Far away-en')
    # The file stays as it is, also where it has no such part.
    self.assertEqual(self.data, before)
    self.assertEqual(self.told({'said': {'trip-2001-01-01': {'text': 'a'}}}), self.told({}))
    self.data['life'] = {}
    self.assertEqual(self.told(own)['says'], {'climb': 'My climb', 'crazy': 'My crazy'})
    self.assertIsNone(road_own.put_together(None, own))

  def test_their_line_of_the_day(self):
    own = road_own.say({}, 'line', 'One', TODAY, 'a')
    own = road_own.say(own, 'line', 'Two', TODAY + DAY, 'b')
    said = [self.told(own, TODAY + n * DAY)['today'] for n in range(7)]
    self.assertEqual(sum(one['text'] in ('One', 'Two') for one in said), 7 - 7 // 5 * 3 - 2)
    self.assertEqual({one['picture'] for one in said}, {'seed'})
    self.assertEqual(said[0]['day'], TODAY)

  def test_a_line_that_they_took_back(self):
    own = road_own.say({}, 'line', 'One', TODAY, 'a')
    own = road_own.say(own, 'says-climb', 'Two', TODAY, 'b')
    own = road_own.add_photo(own, {'id': 'c', 'at': '', 'for': ''})
    left = lambda what: {
      name: len(road_own.take_back(own, what)[name]) for name in ('lines', 'said', 'photos')
    }
    self.assertEqual(left('a'), {'lines': 0, 'said': 1, 'photos': 1})
    self.assertEqual(left('climb'), {'lines': 1, 'said': 0, 'photos': 1})
    self.assertEqual(left('c'), {'lines': 1, 'said': 1, 'photos': 0})
    self.assertEqual(left('d'), {'lines': 1, 'said': 1, 'photos': 1})
    self.assertEqual(road_own.take_back({}, 'a'), {'lines': [], 'said': {}, 'photos': []})

  def test_when_a_photo_was_taken(self):
    asked = 'day-2021-05-02'
    at = lambda *args: datetime(*args)
    for taken, is_sure, key, minute in (
      # The camera knows, or an app that only wrote the day.
      ((at(2021, 5, 2, 9, 30), True), True, asked, '2021-05-02 09:30'),
      ((at(2021, 5, 3, 23), False), True, asked, '2021-05-03 12:00'),
      ((at(2019, 1, 1, 8), True), True, asked, '2019-01-01 08:00'),
      ((at(2027, 3, 1, 8), True), True, '', '2027-03-01 08:00'),
      # Only Google does: when it was saved.
      ((at(2021, 5, 2, 20), False), False, asked, '2021-05-02 12:00'),
      ((at(2021, 5, 20), False), False, asked, '2021-05-20 12:00'),
      ((at(2021, 7, 1), False), False, asked, '2021-05-02 12:00'),
      ((at(2021, 5, 1), False), False, asked, '2021-05-02 12:00'),
      ((at(2027, 2, 28), False), False, asked, '2021-05-02 12:00'),
      ((at(2027, 2, 28), False), False, '', ''),
      ((at(2020, 2, 28), False), False, '', '2020-02-28 12:00'),
      ((None, False), False, asked, '2021-05-02 12:00'),
      ((None, False), False, '', ''),
      ((at(2021, 5, 2, 9, 30), True), True, 'shop', ''),
    ):
      self.assertEqual(road_own.minute_of(taken, is_sure, key, TODAY), minute, (taken, key))


if __name__ == '__main__':
  unittest.main()
