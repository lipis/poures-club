"""Space, for the family (main/family_space.py): Santa on his way, how old we were, and the
two films."""

import os
import re
import sys
import unittest
from collections import namedtuple
from datetime import date
from datetime import timedelta

MAIN = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'main')
sys.path.insert(0, MAIN)

import family_space  # noqa: E402
import i18n  # noqa: E402
import panta_rhei  # noqa: E402

One = namedtuple('One', 'nickname birthday')


def santa(day, **after):
  """Where he is so long after that day began in Greece."""
  return family_space.santa(panta_rhei.midnight(day) + timedelta(**after))


def script(name):
  with open(os.path.join(MAIN, 'static', 'src', 'script', 'site', name), encoding='utf-8') as file:
    return file.read()


class SantaTest(unittest.TestCase):
  def test_he_is_on_his_way_from_the_day_it_left_until_the_year_changes(self):
    for day in (date(2026, 12, 20), date(2027, 1, 2), date(2027, 1, 7), date(2027, 7, 1)):
      self.assertIsNone(santa(day), day)
      self.assertIsNone(santa(day, hours=23, minutes=59), day)
    sleigh = santa(date(2026, 12, 21))
    self.assertEqual(sleigh.at, panta_rhei.midnight(date(2027, 1, 1)))
    self.assertEqual(sleigh.left, timedelta(days=11))
    self.assertEqual(sleigh.km, 11 * 24 * family_space.PACE)
    # The clock of the server is still on the day before for the first two hours.
    self.assertEqual(santa(date(2026, 12, 31), minutes=5).left, timedelta(hours=23, minutes=55))

  def test_he_goes_by_the_moon_on_the_last_day_of_the_year(self):
    sleigh = santa(date(2026, 12, 30))
    self.assertEqual(panta_rhei.to_local(sleigh.moon).strftime('%d/%m %H:%M'), '31/12 09:46')
    there = family_space.santa(sleigh.moon)
    self.assertAlmostEqual(there.km, family_space.MOON, delta=family_space.PACE / 60)

  def test_he_is_here_all_of_the_first_day(self):
    for after in ({}, {'hours': 12}, {'hours': 23, 'minutes': 59}):
      sleigh = santa(date(2027, 1, 1), **after)
      self.assertEqual((sleigh.left, sleigh.km), (timedelta(), 0))
      self.assertEqual(sleigh.at, panta_rhei.midnight(date(2027, 1, 1)))

  def test_the_page_goes_on_with_the_same_numbers(self):
    source = script('santa.ts')
    self.assertIn('const PACE = %d / 3600;' % family_space.PACE, source)
    self.assertIn('const MOON = %s;' % format(family_space.MOON, '_'), source)


class RocketsTest(unittest.TestCase):
  def test_how_old_each_of_us_was(self):
    moon = family_space.BY_KEY['saturn-v']
    people = [
      One('That day', date(1969, 7, 20)),
      One('Nobody knows', None),
      One('A day late', date(1969, 7, 21)),
      One('Almost ten', date(1959, 7, 21)),
      One('Ten', date(1959, 7, 20)),
    ]
    found = [(one.nickname, age) for one, age in family_space.ages(moon, people)]
    self.assertEqual(found, [('Ten', 10), ('Almost ten', 9), ('That day', 0)])

  def test_who_may_be_the_first_on_mars(self):
    today = date(2026, 12, 30)
    people = [
      One('Small', date(2020, 1, 1)),
      One('Nobody knows', None),
      One('18 today', date(2008, 12, 30)),
      One('18 tomorrow', date(2008, 12, 31)),
    ]
    found = [one.nickname for one in family_space.next_ones(people, today)]
    self.assertEqual(found, ['18 tomorrow', 'Small'])

  def test_one_step_after_the_other_with_its_picture(self):
    days = [rocket.day for rocket in family_space.ROCKETS]
    self.assertEqual(days, sorted(days))
    for rocket in family_space.ROCKETS:
      parts = ['starship-ship', 'starship-booster'] if rocket.key == 'starship' else [rocket.key]
      for part in parts:
        path = os.path.join(MAIN, 'static', 'img', 'family', 'rockets', part + '.svg')
        self.assertTrue(os.path.exists(path), part)


class FilmsTest(unittest.TestCase):
  def test_how_they_count_at_a_launch(self):
    for seconds, text in ((-7, 'T−0:07'), (0, 'T+0:00'), (389, 'T+6:29'), (81129, 'T+22:32:09')):
      self.assertEqual(family_space.clock(seconds), text)

  def test_the_clock_of_the_flight_never_goes_back(self):
    last = family_space.FLIGHT[0].starts
    for step in family_space.FLIGHT:
      self.assertLessEqual(last, step.starts, step.key)
      self.assertLess(step.starts, step.ends, step.key)
      self.assertTrue(step.starts <= step.shows <= step.ends, step.key)
      last = step.ends

  def test_it_takes_as_long_as_it_says(self):
    """At the pace of Starship, from the distances of NASA."""
    year, light = 24 * 365.25, 9.461e12  # hours, and km in a light-year
    for key, km, says in (
      ('city', 8, 1 / 3600),
      ('greece', 900, 2 / 60),
      ('earth', 40075, 1.5),
      ('moon', family_space.MOON, 14),
      ('sun', 149.6e6, 7.5 / 12 * year),
      ('planets', 4.35e9, 18 * year),
      ('stars', 4.246 * light, 170000 * year),
      ('galaxy', 1e5 * light, 4e9 * year),
      ('neighbour', 2.5e6 * light, 1e11 * year),
    ):
      self.assertAlmostEqual(km / family_space.PACE / says, 1, delta=0.08, msg=key)

  def test_every_step_is_drawn(self):
    drawn = set(re.findall(r'^  (\w+): .*\n', script('far.ts').split('SHOWS')[1], re.M))
    self.assertEqual({step.key for step in family_space.FAR} - drawn, set())
    flight = script('flight.ts')
    for step in family_space.FLIGHT:
      self.assertRegex(flight, r'\b%s\b' % step.key)

  def test_every_text_is_in_all_the_languages(self):
    told = [*family_space.NAMES.values(), *(rocket.text for rocket in family_space.ROCKETS)]
    for step in family_space.FAR + family_space.FLIGHT:
      told += filter(None, (step.title, step.text, step.fact, step.word, step.takes))
    for words in (i18n.EN, i18n.WORDS['es'], i18n.WORDS['da']):
      self.assertEqual([text for text in told if text not in words], [])


if __name__ == '__main__':
  unittest.main()
