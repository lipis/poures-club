"""A word for two: what is the same word, here and in the browser, and what is kept of it."""

import json
import os
import subprocess
import sys
import unittest

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..')
sys.path.insert(0, os.path.join(ROOT, 'main'))

import pacts

SALT = 'c0ffee'

# (the word, what somebody types, whether it is the word)
TYPED = (
  ('Μπλε πόρτα', 'Μπλε πόρτα', True),
  ('Μπλε πόρτα', ' ΜΠΛΕ ΠΟΡΤΑ!', True),
  ('Μπλε πόρτα', 'mpleporta', True),
  ('Μπλε πόρτα', 'πόρτα', False),
  ('Μπλε πόρτα', 'Μπλε πόρτα και κάτι άλλο', False),
  ('ουρανός', 'ΟΥΡΑΝΟΣ', True),
  ('ουρανός', 'ouranos', True),
  # A keyboard that was left in the other language.
  ('volcano', 'ωολψανο', True),
  ('ποτήρι', 'pothri', True),
  ('ποτήρι', 'pot;hri', True),
  ('año 2002', 'AÑO 2002', True),
  ('año 2002', 'ano2002', True),
  ('снегопад', 'СНЕГОПАД', True),
  ('volcano', 'volcanos', False),
)


class PactsTest(unittest.TestCase):
  def test_the_same_word(self):
    for word, typed, is_it in TYPED:
      with self.subTest(word, typed=typed):
        prints = pacts.prints_of(typed, SALT)
        self.assertEqual(bool(prints & pacts.prints_of(word, SALT)), is_it)
        # Two members with the same word have nothing in common.
        self.assertFalse(prints & pacts.prints_of(word, 'decaf'))

  def test_two_who_dont_spell_it_the_same(self):
    for one, other in (('ποτήρι', 'ποτίρη'), ('αύριο', 'avrio'), ('χιόνι', 'xioni')):
      self.assertTrue(pacts.prints_of(one, SALT) & pacts.prints_of(other, SALT), other)

  def test_the_browser_hears_the_same(self):
    """It has only the prints, and makes one of its own of what somebody types
    (site/pact-word.ts)."""
    asked = [
      (' '.join([SALT, *sorted(pacts.prints_of(word, SALT))]), [typed])
      for word, typed, _is_it in TYPED
    ]
    run = subprocess.run(
      ['node', os.path.join(ROOT, 'tests', 'pact_word.js'), json.dumps(asked)],
      cwd=ROOT,
      capture_output=True,
      text=True,
    )
    self.assertEqual(run.returncode, 0, run.stderr)
    for (word, typed, is_it), heard in zip(TYPED, json.loads(run.stdout), strict=True):
      self.assertEqual(heard, [is_it], (word, typed))

  def test_what_is_kept_of_it(self):
    prints = pacts.prints_of('Μπλε πόρτα', SALT)
    self.assertTrue(all(len(one) == 20 and set(one) <= set('0123456789abcdef') for one in prints))

  def test_a_word_is_long_enough(self):
    for word, is_short in (('όχι', True), ('ό χ ι !', True), ('στοπ', False), ('😀😀😀😀', True)):
      self.assertEqual(pacts.is_short(word), is_short, word)


if __name__ == '__main__':
  unittest.main()
