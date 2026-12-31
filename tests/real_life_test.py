"""The real news of Poures TV (main/real_life.py): what each of them has to have and when it is on,
and how often a browser has one (main/static/src/script/site/tv-real.ts). The last part needs node
and `pnpm install`, as the site does."""

from datetime import date, timedelta
import json
import os
import re
import shutil
import subprocess
import sys
import unittest
from urllib.parse import urlparse

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..')
sys.path.insert(0, os.path.join(ROOT, 'main'))

import clubs  # noqa: E402
import i18n  # noqa: E402
import real_life  # noqa: E402


class TheNewsTest(unittest.TestCase):
  """All that somebody has written in there."""

  def test_each_says_it_in_every_language(self):
    for news in real_life.ALL:
      for name in ('place', 'head', 'line'):
        words = getattr(news, name)
        self.assertEqual(set(words), set(i18n.LANGUAGES), (news.url, name))
        for lang, text in words.items():
          self.assertTrue(text and text == text.strip(), (news.url, name, lang))
          self.assertNotRegex(text, r'  |--|[$€£"\']', (news.url, name, lang))
      for lang in i18n.LANGUAGES:
        self.assertNotRegex(news.head[lang], r'[.!…]$', news.url)
        self.assertRegex(news.line[lang], r'[.!…]$', news.url)
      for words in (news.big, news.unit):
        if isinstance(words, dict):
          self.assertEqual(set(words), set(i18n.LANGUAGES), news.url)

  def test_each_says_where_it_is_from(self):
    for news in real_life.ALL:
      url = urlparse(news.url)
      self.assertEqual(url.scheme, 'https', news.url)
      self.assertRegex(url.netloc, r'(^|\.)%s$' % re.escape(news.site), news.url)

  def test_only_the_grand_slams_and_never_for_long(self):
    for news in real_life.ALL:
      days = (news.until - news.day).days + 1
      if news.big is None:  # one that is being played: two weeks, from the first day to the last
        self.assertIn(days, (14, 15), news.url)
        self.assertEqual(news.club, clubs.TENNIS, news.url)
      else:
        self.assertLessEqual(days, 8, news.url)

  def test_never_two_of_them(self):
    found = sorted(real_life.ALL, key=lambda news: news.day)
    for before, after in zip(found, found[1:]):
      self.assertLess(before.until, after.day, (before.url, after.url))

  def test_each_on_its_own_days(self):
    for news in real_life.ALL:
      for day in (news.day, news.until):
        self.assertIs(real_life.on_air(day), news)
      self.assertIsNone(real_life.on_air(news.day - timedelta(1)))
      self.assertIsNone(real_life.on_air(news.until + timedelta(1)))
    self.assertIsNone(real_life.on_air(date(2002, 7, 3)))


@unittest.skipUnless(shutil.which('node'), 'needs node')
class OnTheScreenTest(unittest.TestCase):
  def test_once_an_hour(self):
    done = subprocess.run(
      ['node', os.path.join(ROOT, 'tests', 'tv_real.js')],
      capture_output=True,
      cwd=ROOT,
      text=True,
      timeout=60,
    )
    self.assertEqual(done.returncode, 0, done.stderr)
    found = json.loads(done.stdout)
    self.assertEqual(found['real'], [0, 60, 120])
    self.assertEqual(found['news'], [*range(150)])  # what is ours doesn't wait for anything
    self.assertEqual(found['forgetful'], [])


if __name__ == '__main__':
  unittest.main()
