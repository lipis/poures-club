"""The pictures of a live match (main/og_live.py and main/live_story.py), also with more
on them than there usually is, its QR codes (main/live_qr.py), and the camera that sees the
court (main/live_stage.py)."""

import io
import os
import re
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'main'))

from PIL import Image, ImageChops

import live_qr
import live_stage
import live_story
import og_live

LONG = 'Κωνσταντίνος-Αλέξανδρος Παπαχατζηκωνσταντίνου'
ADDRESS = 'poures.club/live/2041'
TITLE = 'Χώμα · 27 Δεκεμβρίου 2026'
WIDE, TALL = (1200, 630), (1080, 1920)
STATS = [
  ('Games στη σειρά', ['6', '10'], 1),
  (LONG, ['5/11', '1/10'], 0),
  ('Όλοι οι πόντοι', ['92', '92'], None),
]


def photo(colour=(18, 184, 134)):
  out = io.BytesIO()
  Image.new('RGB', (400, 400), colour).save(out, 'JPEG')
  return out.getvalue()


def two(names=('Alice', 'Bob'), winner=None, serves=0, points=('30', '40'), flag='gr'):
  """The two sides, as control/live.py hands them in."""
  return [
    {
      'name': name,
      'photo': photo() if side else None,
      'flag': flag,
      'serving': side == serves,
      'points': points[side] if points else None,
      'won': None if winner is None else side == winner,
    }
    for side, name in enumerate(names)
  ]


def played(*sets, last=None):
  """The columns of a scoreboard: the sets that are over, and the one that they play."""
  done = [([a, b], [None, 5 if a == 7 else None], 0 if a > b else 1) for a, b in sets]
  return done + ([(list(last), [None, None], None)] if last else [])


THREE = played((7, 6), (4, 6), last=(3, 5))


class LivePicturesTest(unittest.TestCase):
  def opened(self, data, size):
    self.assertLess(len(data), 600 * 1024)  # else WhatsApp shows no picture
    img = Image.open(io.BytesIO(data))
    self.assertEqual((img.format, img.mode, img.size), ('JPEG', 'RGB', size))
    return img

  def changed(self, one, two, size):
    """The part where two of them differ, but for the noise of a JPEG."""
    apart = ImageChops.difference(self.opened(one, size), self.opened(two, size)).convert('L')
    return apart.point(lambda v: 255 * (v > 28)).getbbox()

  def test_a_link_while_they_play(self):
    draw = lambda names=('Alice', 'Bob'), title='', demo=False: og_live.poster(
      two(names), title, 'clay', ADDRESS, demo
    )
    plain = draw()
    # Long names stay in their own half, and on the picture.
    left, _top, right, _bottom = self.changed(plain, draw((LONG, 'Bob')), WIDE)
    self.assertTrue(20 < left < right < 640, (left, right))
    left, _top, right, _bottom = self.changed(plain, draw(('Alice', LONG)), WIDE)
    self.assertTrue(560 < left < right < 1180, (left, right))
    # The name of the tournament is on top, away from the faces.
    self.assertLess(self.changed(plain, draw(title='Poures Open · Τελικός'), WIDE)[3], 150)
    self.assertIsNotNone(self.changed(plain, draw(demo=True), WIDE))

  def test_a_link_when_it_is_over(self):
    sets = played((7, 6), (4, 6), (6, 3))
    for surface in og_live.SURFACES:
      for winner in (0, 1, None):
        sides = two(winner=winner, serves=None, points=None)
        self.opened(og_live.final_score(sides, sets, TITLE, surface, ADDRESS), WIDE)
    sides = two((LONG, LONG), 1, serves=None, points=None)
    self.opened(og_live.final_score(sides, sets, LONG * 2, 'hard', ADDRESS), WIDE)

  def test_whatever_matters_in_a_story_is_in_its_safe_part(self):
    top, bottom = live_story.SAFE_TOP, live_story.SAFE_BOTTOM
    # A post of 4:5 shows no less than that.
    self.assertLessEqual(bottom - top, live_story.WIDTH * 5 / 4)

    def draw(names=('Alice', 'Bob'), sets=THREE, stake=None, serves=0, points=('30', '40')):
      sides = two(names, serves=serves, points=points)
      return live_story.live(sides, sets, TITLE, '1:14', stake, 'clay', 20, ADDRESS)

    now = draw()
    for other in (
      draw((LONG, LONG)),
      draw(serves=1),
      draw(stake=('match', 0, '3 CHAMPIONSHIP POINTS')),
      draw(sets=played(last=(5, 2)), points=None),
      live_story.live(
        two(), THREE, LONG * 2, 'WARM-UP', None, 'clay', 20, 'poures.club/live', demo=True
      ),
    ):
      box = self.changed(now, other, TALL)
      self.assertTrue(top <= box[1] and box[3] <= bottom, box)
      self.assertTrue(30 < box[0] and box[2] < live_story.WIDTH - 30, box)

    def final(names=('Alice', 'Bob'), winner=0, stats=STATS, sets=THREE[:2]):
      sides = two(names, winner, serves=None, points=None)
      return live_story.final(sides, sets, TITLE, '1:14', stats, 'hard', 20, ADDRESS)

    over = final()
    for other in (final((LONG, LONG)), final(winner=1)):
      box = self.changed(over, other, TALL)
      self.assertTrue(top <= box[1] and box[3] <= bottom, box)
    for other in (final(winner=None), final(stats=STATS[:1]), final(stats=[])):
      self.opened(other, TALL)

  def test_nobody_has_to_watch(self):
    for people in (0, 1, 5000):
      data = live_story.live(two(), THREE, TITLE, '1:14', None, 'grass', people, ADDRESS)
      self.opened(data, TALL)


class CodeTest(unittest.TestCase):
  def test_the_middle_of_a_code_is_empty(self):
    """The page puts the faces there. A third of a code can be missing, and a camera has
    enough to do."""
    for link in (ADDRESS, 'https://%s/chair/?k=0123456789ab' % ADDRESS):
      for hole in (live_qr.FACES, live_qr.UMPIRE):
        self.assertLessEqual(hole[0] * hole[1], 0.1)
        code = live_qr.svg(link, 'clay', hole)
        middle = int(re.search(r'viewBox="-3 -3 (\d+)', code).group(1)) / 2 - live_qr.MARGIN
        across, along = (2 * middle * part / 2 for part in hole)
        lines = re.findall(r'M(\S+) (\S+)h(\d+\.\d+)', code)
        self.assertGreater(len(lines), 100)
        for x, y, wide in lines:
          left, right = float(x) - middle, float(x) + float(wide) - middle
          is_beside = right < -across or left > across
          self.assertTrue(is_beside or abs(float(y) - middle) > along, (x, y, wide))


class CameraTest(unittest.TestCase):
  def test_a_court_in_perspective(self):
    for camera, size in ((live_stage.TV, (1600, 900)), (live_story.CAMERA, TALL)):
      ends = []
      for y in (-live_stage.BASELINE, 0, live_stage.BASELINE):
        left, right = (camera.place(side * live_stage.DOUBLES, y) for side in (-1, 1))
        # The same on both sides of the middle, a meter being as wide as it says.
        self.assertAlmostEqual(left[0] + right[0], size[0])
        self.assertAlmostEqual(right[0] - left[0], 2 * live_stage.DOUBLES * left[2])
        self.assertEqual(left[1], right[1])
        self.assertTrue(0 < left[0] and 0 < left[1] < size[1])
        ends.append(left)
      # What is further away is higher and smaller, and what is in the air higher still.
      self.assertTrue(ends[0][1] > ends[1][1] > ends[2][1])
      self.assertTrue(ends[0][2] > ends[1][2] > ends[2][2])
      self.assertLess(camera.place(0, 0, live_stage.NET)[1], camera.place(0, 0)[1])


if __name__ == '__main__':
  unittest.main()
