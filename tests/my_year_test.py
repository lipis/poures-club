from datetime import date
import io
import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'main'))

from PIL import Image

import my_year
import review
import year_story


def match(day, p1, p2, s1, s2, elo1=1500, elo2=1500, d1=10, d2=-10):
  return (day, p1, p2, s1, s2, elo1, elo2, d1, d2)


class MyYearTest(unittest.TestCase):
  def setUp(self):
    self.story = review.year_review(
      [
        match(date(2025, 5, 1), 'a', 'b', 2, 0),
        match(date(2026, 1, 10), 'a', 'b', 2, 1, 1510, 1490, 10, -10),
        match(date(2026, 2, 3), 'a', 'c', 2, 0, 1520, 1500, 10, -10),
        match(date(2026, 3, 9), 'b', 'a', 2, 0, 1480, 1530, 12, -12),
        match(date(2026, 3, 9), 'a', 'b', 1, 1, 1530, 1480, 0, 0),
      ],
      2026,
    )
    self.stats = {st['player']: st for st in self.story['players']}

  def arts(self, player, **kwargs):
    return [slide.art for slide in my_year.slides(self.stats[player], **kwargs)]

  def test_the_spotlight_is_christmas_to_january_7(self):
    for day, year in (
      (date(2026, 12, 24), None),
      (date(2026, 12, 25), 2026),
      (date(2026, 12, 31), 2026),
      (date(2027, 1, 7), 2026),
      (date(2027, 1, 8), None),
      (date(2027, 7, 1), None),
    ):
      self.assertEqual(my_year.featured(day), year, day)
    for day, year in (
      (date(2026, 11, 30), None),
      (date(2026, 12, 1), 2026),
      (date(2027, 1, 7), 2026),
      (date(2027, 1, 8), None),
    ):
      self.assertEqual(my_year.tree_year(day), year, day)
    self.assertFalse(my_year.is_ready(2026, date(2026, 12, 24)))
    self.assertTrue(my_year.is_ready(2026, date(2026, 12, 25)))
    self.assertTrue(my_year.is_ready(2026, date(2027, 7, 1)))
    self.assertFalse(my_year.is_ready(2027, date(2026, 12, 25)))
    self.assertTrue(my_year.is_ready_day(date(2026, 12, 25)))
    self.assertFalse(my_year.is_ready_day(date(2026, 12, 26)))

  def test_numbers_for_the_slides(self):
    a = self.stats['a']
    self.assertEqual(a['form'], [1, 1, -1, 0])
    self.assertEqual(a['path'], [1520, 1530, 1518])
    self.assertEqual((a['peak_elo'], a['peak_date']), (1530, date(2026, 2, 3)))
    self.assertEqual(a['best_run'], [(date(2026, 1, 10), 'b'), (date(2026, 2, 3), 'c')])
    self.assertEqual(a['months'][:4], [1, 1, 2, 0])
    # Three matches with b: a win, a loss and a draw.
    self.assertEqual(a['rival'], {'player': 'b', 'matches': 3, 'wins': 1, 'losses': 1})

  def test_slides_leave_out_what_did_not_happen(self):
    won = my_year.awards(self.story, 'a')
    self.assertIn('Ασταμάτητος', [name for _emoji, name, _line, _value in won])
    self.assertEqual(
      self.arts('a', won=won),
      ['start', 'matches', 'wins', 'elo', 'streak', 'rival', 'best-win', 'awards', 'end'],
    )
    # c lost the one match they played: no streak, no best win, no award.
    self.assertEqual(self.arts('c'), ['start', 'matches', 'wins', 'elo', 'rival', 'end'])
    slides = {slide.art: slide for slide in my_year.slides(self.stats['c'])}
    self.assertEqual(slides['wins'].title, 'Οι νίκες έρχονται')
    self.assertEqual(slides['elo'].title, 'Elo {end}')
    self.assertIn('πρώτη σου χρονιά', slides['start'].text)

  def test_live_until_the_year_ends(self):
    def text(**kwargs):
      return ' '.join(slide.text for slide in my_year.slides(self.stats['a'], won=[1], **kwargs))

    self.assertIn('τώρα είσαι', text(live=True))
    self.assertNotIn('τώρα είσαι', text())

  def test_every_text_has_its_english(self):
    import i18n

    texts = [award[2] for award in my_year.AWARDS] + [award[4] for award in my_year.AWARDS]
    for player in 'abc':
      for won in ((), (1,), (1, 2)):
        for on in (True, False):
          for slide in my_year.slides(self.stats[player], won=won, festive=on, live=on):
            texts += [slide.title, slide.text]
    self.assertEqual([text for text in set(texts) if text not in i18n.EN], [])

  def test_chart(self):
    points, top = my_year.chart([1500, 1520, 1510])
    self.assertEqual(top, 1)
    self.assertEqual([x for x, _y in points], [0, 160, 320])
    self.assertLess(points[1][1], points[2][1])
    self.assertEqual(len(my_year.chart([1500, 1500])[0]), 2)

  def test_picture(self):
    data = year_story.story(
      year=2026,
      name='Someone With A Rather Long Nickname',
      line='Elo 1,518 (+8)',
      surface='clay',
      tiles=[('42', 'matches'), ('30', 'wins'), ('1,530', 'Highest Elo'), ('7', 'Best streak')],
      rival='Bob',
      rival_line='12 matches',
    )
    self.assertEqual(Image.open(io.BytesIO(data)).size, (1080, 1920))


if __name__ == '__main__':
  unittest.main()
