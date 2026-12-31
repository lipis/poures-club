"""The real news of Poures TV (main/real_life.py): what each of them has to have, when it is on, and
whose turn it is."""

from datetime import date, timedelta
import os
import re
import sys
import unittest
from urllib.parse import urlparse

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'main'))

import clubs  # noqa: E402
import i18n  # noqa: E402
import real_life  # noqa: E402

DAY = date(2031, 3, 10)


def one(key, day=DAY, until=date(2031, 12, 31), club=None):
  about = dict.fromkeys(('place', 'big', 'head', 'line', 'site', 'url'), '')
  return real_life.news(key, day, until, club=club, **about)


def keys(found):
  return [news.key for news in found]


class TheNewsTest(unittest.TestCase):
  """All that somebody has written in there."""

  def test_each_says_it_in_every_language(self):
    self.assertEqual(set(real_life.LANGUAGES), set(i18n.LANGUAGES))
    for news in real_life.ALL:
      for name in ('place', 'head', 'line'):
        words = getattr(news, name)
        self.assertEqual(set(words), set(i18n.LANGUAGES), (news.key, name))
        for lang, text in words.items():
          self.assertTrue(text and text == text.strip(), (news.key, name, lang))
          self.assertNotRegex(text, r'  |--|[$€£"\']', (news.key, name, lang))
      for lang in i18n.LANGUAGES:
        self.assertNotRegex(news.head[lang], r'[.!…]$', news.key)
        self.assertRegex(news.line[lang], r'[.!…]$', news.key)
      for words in (news.big, news.unit):
        if isinstance(words, dict):
          self.assertEqual(set(words), set(i18n.LANGUAGES), news.key)

  def test_each_says_where_it_is_from(self):
    self.assertEqual(len({news.key for news in real_life.ALL}), len(real_life.ALL))
    for news in real_life.ALL:
      self.assertRegex(news.key, r'^[a-z0-9-]+$')  # it goes in an address, between commas
      url = urlparse(news.url)
      self.assertEqual(url.scheme, 'https', news.key)
      self.assertRegex(url.netloc, r'(^|\.)%s$' % re.escape(news.site), news.key)
      self.assertIn(news.club, (None, *(key for key, _icon, _name in clubs.CLUBS)), news.key)

  def test_each_goes_off_the_air(self):
    for news in real_life.ALL:
      # What is coming goes off the day before, and has no figure but the days that are left.
      self.assertEqual(real_life.is_coming(news), news.big is None, news.key)
      if real_life.is_coming(news):
        self.assertEqual(news.day - news.until, timedelta(1), news.key)
      # Nobody hears of anything for longer than a year.
      self.assertLess(news.until - news.day, timedelta(366), news.key)


class OnAirTest(unittest.TestCase):
  def on_air(self, found, today=DAY, clubs_of=(), are_ours=True):
    from unittest import mock

    with mock.patch.object(real_life, 'ALL', found):
      return keys(real_life.on_air(today, clubs_of, are_ours))

  def test_the_closest_to_today_first(self):
    week = timedelta(7)
    old = one('old', DAY - 5 * week, club=clubs.CHESS)
    new = one('new', DAY - week, club=clubs.TENNIS)
    soon = one('soon', DAY + 2 * week, DAY + 2 * week - timedelta(1), club=clubs.TENNIS)
    out_there = one('out-there', DAY)
    found = [old, soon, out_there, new]
    self.assertEqual(self.on_air(found), ['new', 'soon', 'old'])
    self.assertEqual(self.on_air(found, are_ours=False), ['out-there'])
    # On its own day what was coming isn't any more.
    self.assertEqual(self.on_air(found, soon.until), ['soon', 'new', 'old'])
    self.assertEqual(self.on_air(found, soon.day), ['new', 'old'])

  def test_nothing_before_it_happens_or_when_it_is_old(self):
    news = one('news', DAY, DAY + timedelta(3))
    days = {n: self.on_air([news], DAY + timedelta(n), are_ours=False) for n in range(-1, 5)}
    self.assertEqual([n for n, found in days.items() if found], [0, 1, 2, 3])

  def test_a_closed_club_is_only_for_who_is_in_it(self):
    for club in clubs.CLOSED:
      found = [one('closed', club=club), one('open', club=clubs.TENNIS)]
      self.assertEqual(self.on_air(found), ['open'])
      self.assertEqual(self.on_air(found, clubs_of=[clubs.TENNIS]), ['open'])
      self.assertEqual(self.on_air(found, clubs_of=[club]), ['closed', 'open'])


class TurnTest(unittest.TestCase):
  def test_their_own_clubs_first_and_none_twice(self):
    found = [
      one('tennis', club=clubs.TENNIS),
      one('chess', club=clubs.CHESS),
      one('ride', club=clubs.CYCLING),
      one('match', club=clubs.CHESS),
    ]
    had = []
    for _ in found:
      had.append(real_life.turn(found, had, [clubs.CHESS]).key)
    self.assertEqual(had, ['chess', 'match', 'tennis', 'ride'])
    # And then the one from longest ago.
    self.assertEqual(real_life.turn(found, had, [clubs.CHESS]).key, 'chess')
    self.assertEqual(real_life.turn(found, ['ride', 'chess', 'match', 'tennis']).key, 'ride')
    # What isn't on any more is in nobody's way.
    self.assertEqual(real_life.turn(found[:1], ['gone', 'tennis']).key, 'tennis')

  def test_the_news_at_eight(self):
    old = [one('n%d' % n, DAY - timedelta(30 + n)) for n in range(3)]
    new = one('new', DAY - timedelta(1))
    self.assertEqual(real_life.of_the_day([new, *old], DAY), new)
    # With nothing new it is another one every day, and the same one all day.
    days = [real_life.of_the_day(old, DAY + timedelta(n)).key for n in range(3)]
    self.assertEqual(sorted(days), ['n0', 'n1', 'n2'])


if __name__ == '__main__':
  unittest.main()
