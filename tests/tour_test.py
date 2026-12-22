"""The tour of the clubs: which slides, in what order (tour.py)."""

import os
import sys
import unittest

MAIN = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'main')
sys.path.insert(0, MAIN)

import clubs  # noqa: E402
import i18n  # noqa: E402
import og_scenes  # noqa: E402
import tour  # noqa: E402

OPEN = list(tour.STOPS)


class TourTest(unittest.TestCase):
  def test_clubs_in_club_order_and_each_opens_with_its_cover(self):
    slides = tour.slides(OPEN)
    stops = list(dict.fromkeys(slide.club for slide in slides if slide.club))
    self.assertEqual(stops, [key for key in clubs.KEYS if key in OPEN])
    for key in stops:
      self.assertEqual(next(s for s in slides if s.club == key).art, 'cover')
    self.assertEqual(slides[0].art, 'hello')
    self.assertEqual(slides[-1].art, 'end')
    ids = [slide.id for slide in slides]
    self.assertEqual(len(ids), len(set(ids)))

  def test_a_closed_club_has_no_stop(self):
    keys = [key for key in OPEN if key != clubs.AGENTS]
    self.assertNotIn(clubs.AGENTS, [slide.club for slide in tour.slides(keys + ['padel'])])

  def test_founders_get_their_own(self):
    plain, founder = tour.slides(OPEN), tour.slides(OPEN, founder=True)
    arts = [slide.art for slide in founder if not slide.club]
    self.assertEqual(arts, ['hello', 'dec', 'perks', 'end'])
    self.assertEqual([slide.art for slide in plain if not slide.club], ['hello', 'end'])
    self.assertNotEqual(founder[0].title, plain[0].title)

  def test_a_first_sign_in_is_welcomed_by_name(self):
    self.assertEqual(tour.slides(OPEN, new=True)[0], tour.HELLO_NEW)
    self.assertEqual(tour.slides(OPEN, new=True)[1:], tour.slides(OPEN)[1:])
    self.assertEqual(tour.slides(OPEN, founder=True, new=True)[0], tour.HELLO_FOUNDER)
    self.assertIn(tour.HELLO_NEW.title, i18n.EN)

  def test_every_word_has_its_english(self):
    for founder in (False, True):
      for slide in tour.slides(OPEN, founder=founder):
        for text in (slide.title, slide.text):
          if any('α' <= letter <= 'ω' for letter in text):
            self.assertTrue(text in i18n.EN, text)

  def test_nadal_has_his_own_slide_in_tennis(self):
    arts = [slide.art for slide in tour.slides(OPEN) if slide.club == clubs.TENNIS]
    self.assertEqual(arts, ['cover', 'elo', 'challenge', 'slam', 'rafa', 'page'])

  def test_every_scene_has_its_picture(self):
    for key in og_scenes.LOOKS:
      path = os.path.join(MAIN, 'static', 'img', 'tour', '%s.jpg' % key)
      self.assertTrue(os.path.exists(path), path)


if __name__ == '__main__':
  unittest.main()
