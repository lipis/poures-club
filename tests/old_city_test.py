"""What the paper of the old city says (main/old_city.py)."""

from datetime import datetime, timedelta
import os
import re
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'main'))

import i18n  # noqa: E402
import old_city  # noqa: E402

# What nobody but us may hear of (control/tv_old_city.py).
CLOSED = r'(?i)poker|πόκερ|πόκα|покер|New York|PSOP|event|\bgang\b|συμμορ|\bband[ae]\b|банд|casino'
LONGEST = 86  # letters: two lines under the picture in a small window. None are in English.
NIGHT = {'year': 2026, 'hour': '01:00', 'count': 10}


class OldCityTest(unittest.TestCase):
  def everything_said(self):
    """[(what it is, what it says)]"""
    pages = [(page.key, page.said) for page in old_city.FOR_ALL + old_city.FOR_US]
    wires = [(wire.sender, wire.said) for wire in (*old_city.WIRES, old_city.TO_THE_GANG)]
    whys = [('why ' + name, words) for name, words in old_city.WHY.items()]
    rest = [('unlit', old_city.UNLIT), ('lit', old_city.LIT), ('hats', old_city.HATS)]
    return pages + wires + whys + rest

  def test_it_says_everything_in_every_language(self):
    for key, words in self.everything_said():
      self.assertEqual(set(words), set(i18n.LANGUAGES), key)
      for lang, text in words.items():
        text = text.format(**NIGHT)
        self.assertEqual(text, text.strip(), (key, lang))
        self.assertNotRegex(text, r'  |--|[$€£"\']', (key, lang))
        self.assertRegex(text, r'[.!?;][»”«]?$|»\\.$', (key, lang))
        if lang != 'en':
          self.assertLessEqual(len(text), LONGEST, (key, lang))

  def test_no_two_pages_are_the_same(self):
    pages = old_city.FOR_ALL + old_city.FOR_US
    for name in ('key', 'head', 'under'):
      self.assertEqual(len({getattr(page, name) for page in pages}), len(pages), name)
    for page in pages:
      for text in (page.over, page.head, page.under):
        self.assertNotRegex(text, '[Α-ωА-я"\']', page.key)
        self.assertLessEqual(len(text), 72, page.key)

  def test_whoever_isnt_in_on_it_hears_nothing(self):
    for page in old_city.FOR_ALL:
      self.assertNotRegex(' '.join([page.over, page.head, page.under, *page.said.values()]), CLOSED)
    for wire in old_city.WIRES:
      self.assertNotRegex(
        ' '.join([wire.sender, wire.to, *wire.lines, *wire.said.values()]), CLOSED
      )
    for name in ('gazette', 'lamps', 'telegram'):
      self.assertNotRegex(' '.join(old_city.WHY[name].values()), CLOSED)
    for words in (old_city.LIT, old_city.UNLIT):
      self.assertNotRegex(' '.join(words.values()), CLOSED)
    self.assertNotRegex(old_city.PAPER + old_city.OFFICE, CLOSED)

  def test_it_is_there_for_one_evening(self):
    second = timedelta(seconds=1)
    for now, is_on in (
      (old_city.BEGINS - second, False),
      (old_city.BEGINS, True),
      (datetime(2026, 12, 31, 22), True),  # midnight here
      (old_city.ENDS - second, True),  # and the last second of the year over there
      (old_city.ENDS, False),
    ):
      self.assertEqual(old_city.is_on(now), is_on, now)

  def test_nothing_is_late_or_early(self):
    """There is enough to say on both sides of midnight, and nothing falls after it has landed."""
    for pile, least in ((old_city.FOR_ALL, 8), (old_city.FOR_US, 7), (old_city.WIRES, 1)):
      eve, new = (old_city.true_now(pile, is_new) for is_new in (False, True))
      self.assertGreaterEqual(min(len(eve), len(new)), least)
      self.assertTrue(all(one in eve or one in new for one in pile))
    for one in old_city.true_now(old_city.FOR_ALL, True):
      self.assertIsNone(re.search('at midnight|after midnight', one.said['en']), one.key)
    self.assertEqual(old_city.dateline(False), 'December 31, 1862')
    self.assertEqual(old_city.dateline(True), 'January 1, 1863')


if __name__ == '__main__':
  unittest.main()
