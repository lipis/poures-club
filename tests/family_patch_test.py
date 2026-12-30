"""The missions of the small ones of a family (main/family_patch.py)."""

from collections import namedtuple
from datetime import datetime, timedelta
import os
import sys
import unittest

import flask

MAIN = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'main')
sys.path.insert(0, MAIN)

import family_patch  # noqa: E402
import family_space  # noqa: E402

Db = namedtuple('Db', 'drawing card face came', defaults=('', '', 0, None))

NOW = datetime(2026, 12, 30, 12)
HOUR = timedelta(hours=1)
PATCHES = os.path.join(MAIN, 'static', 'img', 'family', 'patches')


def sheet(at, year=''):
  """The name of a drawing that was made then (family_room.py)."""
  ms = int((at - datetime(1970, 1, 1)) / timedelta(milliseconds=1))
  return '%d-%d' % (5, ms) + ('-%s' % year if year else '')


class FamilyPatchTest(unittest.TestCase):
  def test_every_mission_has_all_that_it_takes(self):
    keys = [task.key for patch in family_patch.PATCHES for task in patch.tasks]
    self.assertEqual(len(keys), len(set(keys)))  # they are saved without their mission
    for patch in family_patch.PATCHES:
      for part in ('', '-plan', '-suit', '-stripes'):
        self.assertTrue(os.path.exists(os.path.join(PATCHES, patch.key + part + '.svg')), part)
      for task in patch.tasks:
        self.assertIn(task.kind, family_patch.ICONS)
    self.assertTrue(os.path.exists(os.path.join(PATCHES, 'next.svg')))

  def test_space_is_all_the_rockets_and_both_films(self):
    space = family_patch.SPACE
    rockets = [task.key for task in space.tasks if task.kind == 'rocket']
    self.assertEqual(rockets, [rocket.key for rocket in family_space.ROCKETS])
    self.assertEqual([task.key for task in space.tasks if task.kind == 'film'], ['far', 'flight'])

  def test_it_is_done_with_the_last_stitch(self):
    space, done = family_patch.SPACE, {}
    for number, task in enumerate(space.tasks):
      self.assertIsNone(family_patch.finished(space, done))
      self.assertEqual(family_patch.left(space, done), list(space.tasks[number:]))
      done[task.key] = NOW + number * HOUR
    self.assertEqual(family_patch.left(space, done), [])
    self.assertEqual(family_patch.finished(space, done), NOW + (len(space.tasks) - 1) * HOUR)

  def test_what_they_did_last(self):
    def last(done=(), now=NOW, **db):
      with flask.Flask(__name__).test_request_context():
        deed = family_patch.last_deed(family_patch.SPACE, dict(done), Db(**db), now)
      return deed and (deed.at, '%s %s' % (deed.icon, deed.text))

    self.assertIsNone(last())
    ago = lambda hours: NOW - hours * HOUR
    came = {'came': ago(9)}
    self.assertEqual(last(**came), (ago(9), '🔔 Μπήκε στο σπίτι'))
    selfie = int((ago(8) - datetime(1970, 1, 1)).total_seconds() * 1000)
    self.assertEqual(last(**came, face=selfie), (ago(8), '🤳 Έβγαλε selfie'))
    drew = {**came, 'face': selfie, 'drawing': sheet(ago(7))}
    self.assertEqual(last(**drew), (ago(7), '🖍️ Ζωγράφισε κάτι καινούριο'))
    flew = {'vostok': ago(6), 'saturn-v': ago(5)}
    self.assertEqual(last(flew, **drew), (ago(5), '🚀 Έστειλε πύραυλο: Saturn V'))
    seen = {**flew, 'far': ago(4)}
    self.assertEqual(last(seen, **drew), (ago(4), '🎬 Είδε ταινία: Πόσο μικροί είμαστε'))
    # Of a card for the new year nobody hears what it is before midnight.
    card = {**drew, 'card': sheet(ago(3), 2027)}
    self.assertEqual(last(seen, **card), (ago(3), '🤫 Έφτιαξε κάτι κρυφό'))
    year = datetime(2026, 12, 31, 22)  # in Greece
    self.assertEqual(last(seen, now=year - HOUR, **card)[1], '🤫 Έφτιαξε κάτι κρυφό')
    self.assertEqual(last(seen, now=year, **card)[1], '🖍️ Ζωγράφισε κάτι καινούριο')

  def test_the_days_are_those_of_greece(self):
    late = datetime(2026, 12, 29, 21, 59)  # a minute before midnight
    self.assertEqual(family_patch.days_ago(late, NOW), 1)
    self.assertEqual(family_patch.days_ago(late + timedelta(minutes=1), NOW), 0)


if __name__ == '__main__':
  unittest.main()
