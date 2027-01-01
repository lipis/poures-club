"""The story of a pass (box_story.py): for every sport and every job, with short names and with
long ones, for whoever has players and for whoever looks for one."""

import io
import os
import sys
import unittest

# config reads this once, when it is first imported: see tests/app_test.py.
os.environ['POURES_TESTING'] = '1'
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'main'))

from PIL import Image  # noqa: E402
from PIL import ImageChops  # noqa: E402

import box_story as story  # noqa: E402
from live_story import SAFE_BOTTOM  # noqa: E402
from live_story import SAFE_TOP  # noqa: E402
import teams  # noqa: E402

LONG = 'Μαξιμιλιάνα Αντικωνσταντινουπολιτάνικο-Παπαχαραλαμποπούλου'
HIRED = 'Στην ομάδα: Bob', 'Καθήκοντα: Φωνάζεις από την κερκίδα'
LOOKS = 'Ψάχνει παίχτη', 'Εμπειρία δεν ζητάμε.'


def held_up(name='Kenji Drop', sport='tennis', role=teams.ROLES[0], below=None, bobs=0, **more):
  job = {
    'icon': role.icon,
    'role': role.name,
    'sport': teams.SPORTS[sport],
    'key': sport,
    'zones': ['Κερκίδα', 'Καντίνα', 'Γήπεδο'],
    'plays': more.get('plays', False),
  }
  data = story.held_up(
    {'name': name, 'photo': more.get('photo'), 'flag': more.get('flag', 'jp')},
    job,
    more.get('court', 'melbourne'),
    2026,
    below or (HIRED if bobs else LOOKS),
    [(None, 'Bob')] * bobs,
    'Poures Club',
    'poures.club',
  )
  return Image.open(io.BytesIO(data)).convert('RGB')


def changed(one, other):
  """The box around whatever isn't the same on two pictures, but for what a JPEG does."""
  apart = ImageChops.difference(one, other).convert('L').point(lambda v: 255 if v > 40 else 0)
  return apart.getbbox()


class BoxStoryTest(unittest.TestCase):
  def test_every_job_and_every_sport(self):
    # Each job once, in the last sport that has it: all three sports have one of their own.
    jobs = {key: sport for sport, keys in teams.SEATS.items() for key in keys}
    self.assertEqual(set(jobs), set(teams.ROLE))
    jobs |= {'main': 'tennis'}
    self.assertEqual(set(jobs.values()), set(teams.SPORTS))
    seen = set()
    for key, sport in jobs.items():
      with self.subTest(sport=sport, role=key):
        image = held_up(sport=sport, role=teams.ROLE[key], bobs=1)
        self.assertEqual(image.size, (story.WIDTH, story.HEIGHT))
        seen.add(image.tobytes())
    self.assertEqual(len(seen), len(jobs))
    # One that isn't offered any more has an icon too.
    held_up(role=teams.role_of('Μασέρ'))

  def test_all_that_it_says_can_be_seen(self):
    # Over and under that Instagram has its own, and there is only what is behind the pass.
    short = held_up('Ada L')
    for bobs in (0, 5):
      left, top, right, bottom = changed(short, held_up(LONG, below=(LONG, LONG * 2), bobs=bobs))
      self.assertGreaterEqual(left, 40)
      self.assertGreaterEqual(top, SAFE_TOP)
      self.assertLessEqual(right, story.WIDTH - 40)
      self.assertLessEqual(bottom, SAFE_BOTTOM + 40)  # with the shadow of the plate

  def test_a_name_in_one_word_or_none(self):
    kenji = held_up()
    for name in ('Πελέ', '', '🎾'):
      with self.subTest(name):
        self.assertIsNotNone(changed(held_up(name), kenji))

  def test_only_a_member_goes_on_the_court(self):
    left, top, right, bottom = changed(held_up(), held_up(plays=True))
    self.assertGreater(left, story.WIDTH / 2)
    self.assertGreater(top, 1200)
    self.assertLess(right - left, story.WIDE / 2)

  def test_the_court_is_the_one_of_the_season(self):
    courts = {
      held_up(court=court).getpixel((60, 900)) for court in ('melbourne', 'paris', 'london')
    }
    self.assertEqual(len(courts), 3)


if __name__ == '__main__':
  unittest.main()
