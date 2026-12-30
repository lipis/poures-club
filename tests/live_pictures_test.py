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
import live_score
import live_stage
import live_story
import og_courts
import og_live
import seasons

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
CLAY, HARD, GRASS = [(name, 'POURES CLUB') for name in ('clay', 'hard', 'grass')]
SLAMS = [name for name in og_courts.COURTS if name not in ('clay', 'hard', 'grass')]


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
    for name, winner in (('hard', 0), ('clay', 1), ('grass', None)):
      sides = two(winner=winner, serves=None, points=None)
      self.opened(og_live.final_score(sides, sets, TITLE, name, ADDRESS), WIDE)
    sides = two((LONG, LONG), 1, serves=None, points=None)
    self.opened(og_live.final_score(sides, sets, LONG * 2, 'hard', ADDRESS), WIDE)

  def test_whatever_matters_in_a_story_is_in_its_safe_part(self):
    top, bottom = live_story.SAFE_TOP, live_story.SAFE_BOTTOM
    # A post of 4:5 shows no less than that.
    self.assertLessEqual(bottom - top, live_story.WIDTH * 5 / 4)

    def draw(names=('Alice', 'Bob'), sets=THREE, stake=None, serves=0, points=('30', '40')):
      sides = two(names, serves=serves, points=points)
      return live_story.live(sides, sets, TITLE, '1:14', stake, CLAY, 20, ADDRESS)

    now = draw()
    for other in (
      draw((LONG, LONG)),
      draw(serves=1),
      draw(stake=('match', 0, '3 CHAMPIONSHIP POINTS')),
      draw(sets=played(last=(5, 2)), points=None),
      live_story.live(
        two(), THREE, LONG * 2, 'WARM-UP', None, CLAY, 20, 'poures.club/live', demo=True
      ),
    ):
      box = self.changed(now, other, TALL)
      self.assertTrue(top <= box[1] and box[3] <= bottom, box)
      self.assertTrue(30 < box[0] and box[2] < live_story.WIDTH - 30, box)

    def final(names=('Alice', 'Bob'), winner=0, stats=STATS, sets=THREE[:2]):
      sides = two(names, winner, serves=None, points=None)
      return live_story.final(sides, sets, TITLE, '1:14', stats, HARD, 20, ADDRESS)

    over = final()
    for other in (final((LONG, LONG)), final(winner=1)):
      box = self.changed(over, other, TALL)
      self.assertTrue(top <= box[1] and box[3] <= bottom, box)
    for other in (final(winner=None), final(stats=STATS[:1]), final(stats=[])):
      self.opened(other, TALL)

  def test_nobody_has_to_watch(self):
    for people in (0, 1, 5000):
      data = live_story.live(two(), THREE, TITLE, '1:14', None, GRASS, people, ADDRESS)
      self.opened(data, TALL)

  def test_the_courts_of_the_slams(self):
    """Each looks like the real one, on all four pictures, and is like no other court."""
    over, sets = two(winner=1, serves=None, points=None), played((7, 6), (4, 6), (6, 3))
    self.assertEqual({*seasons.LOOKS.values(), seasons.FINALS}, set(SLAMS))
    seen = set()
    for name in ('hard', *SLAMS):
      # What its boards say is the name of the Slam, however long that is.
      where = name, LONG if name == 'paris' else 'POURES OPEN'
      for size, data in (
        (WIDE, og_live.poster(two(), 'Poures Open', name, ADDRESS)),
        (WIDE, og_live.final_score(over, sets, 'Poures Open', name, ADDRESS)),
        (TALL, live_story.live(two(), THREE, TITLE, '1:14', None, where, 40, ADDRESS)),
        (TALL, live_story.final(over, sets, TITLE, '1:14', STATS, where, 40, ADDRESS)),
      ):
        self.opened(data, size)
        self.assertNotIn(data, seen, name)
        seen.add(data)

  def test_the_crown_of_the_finals(self):
    """It is on whoever has won them, above their face, and changes nothing else."""
    over, sets = two(winner=0, serves=None, points=None), played((6, 3), (6, 4))
    link = lambda crowned: og_live.final_score(over, sets, TITLE, 'finals', ADDRESS, crowned)
    left, top, right, bottom = self.changed(link(False), link(True), WIDE)
    self.assertTrue(200 < left < 292 < right < 384, (left, right))
    self.assertTrue(80 < top and bottom < 270, (top, bottom))
    where = 'finals', 'POURES FINALS'
    # In the story it was hanging in the rings of light until then.
    story = lambda crowned: live_story.final(
      over, sets, TITLE, '1:14', STATS, where, 40, ADDRESS, crowned
    )
    left, top, right, bottom = self.changed(story(False), story(True), TALL)
    self.assertTrue(330 < left and right < 610, (left, right))
    self.assertTrue(top < 180 and 560 < bottom < 800, (top, bottom))


class CourtsTest(unittest.TestCase):
  """The colours of the courts are written twice: for the pages in courts.css, and for the
  pictures in og_courts.py."""

  # What each of them is called in the style.
  NAMES = {
    'inside': '--ct-in',
    'outside': '--ct-out',
    'stripes': '--ct-stripe',
    'wall': '--ct-wall',
    'trim': '--ct-trim',
    'seats': '--ct-seat',
    'paper': '--tv-paper',
    'lit': '--lit',
    'big': '--big',
    'door': '--ct-rim',
  }

  def setUp(self):
    style = os.path.join(os.path.dirname(og_courts.__file__), 'static', 'src', 'style')
    with open(os.path.join(style, 'open-color.css'), encoding='utf-8') as source:
      self.colours = {
        name: tuple(int(value[at : at + 2], 16) for at in (0, 2, 4))
        for name, value in re.findall(r'(--oc-[a-z]+(?:-\d)?): #([0-9a-f]{6});', source.read())
      }
    with open(os.path.join(style, 'courts.css'), encoding='utf-8') as source:
      rules = source.read().split('\n}\n')[0]
    plain, *courts = re.split(r"&\[data-(?:look|surface)='([a-z-]+)'\] \{", rules)
    self.courts = {'hard': self.values(plain)}
    for name, rule in zip(courts[::2], courts[1::2]):
      self.courts[name] = {**self.courts['hard'], **self.values(rule)}

  def values(self, rule):
    return dict(re.findall(r'(--[a-z-]+): ([^;]+);', rule))

  def colour(self, value):
    """(red, green, blue) of what the style says."""
    found = re.findall(r'var\((--oc-[a-z0-9-]+)\)(?: (\d+)%)?', value)
    one = self.colours[found[0][0]]
    if not value.startswith('color-mix(in srgb'):
      return one
    share, two = int(found[0][1]) / 100, self.colours[found[1][0]]
    return tuple(a * share + b * (1 - share) for a, b in zip(one, two))

  def test_the_pictures_have_the_colours_of_the_pages(self):
    self.assertEqual(set(self.courts), set(og_courts.COURTS))
    same = 0
    for name, said in self.courts.items():
      court = og_courts.COURTS[name]
      for field, key in self.NAMES.items():
        value, mine = said.get(key), getattr(court, field)
        if field in ('stripes', 'trim'):
          self.assertEqual(value is None, mine is None, (name, field))
        if value is None or mine is None:
          continue  # og_courts.py works it out from the ground
        for a, b in zip(self.colour(value), mine):
          self.assertAlmostEqual(a, b, delta=1, msg='%s %s' % (name, field))
        same += 1
    self.assertGreater(same, 50)

  def test_every_court_is_in_its_own_colours(self):
    """On the pages too: no two of them have the same ground."""
    grounds = [(court.inside, court.outside) for court in og_courts.COURTS.values()]
    self.assertEqual(len(set(grounds)), len(og_courts.COURTS))
    # What is behind each of the Slams is drawn, for the pages and for the story.
    static = os.path.join(os.path.dirname(og_courts.__file__), 'static')
    for name in SLAMS:
      self.assertTrue(og_courts.COURTS[name].view)
      art = re.search(r"url\('/p/(\S+)'\)", self.courts[name]['--ct-art']).group(1)
      self.assertTrue(os.path.exists(os.path.join(static, art)), art)


class CodeTest(unittest.TestCase):
  def test_its_corners_are_in_the_colour_of_the_court(self):
    self.assertEqual(set(live_qr.COURTS), set(og_courts.COURTS))
    codes = {live_qr.svg(ADDRESS, court) for court in live_qr.COURTS}
    self.assertEqual(len(codes), len(live_qr.COURTS))
    for court, colour in live_qr.COURTS.items():
      self.assertEqual(live_qr.svg(ADDRESS, court).count('fill="%s"' % colour), 3)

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

  def test_words_on_the_ground(self):
    """However many letters they have, they are no wider than they may be."""
    _x, y, meter = live_stage.place(0, 14.5)
    for words in ('PARIS', 'ΚΑΛΟΚΑΙΡΙΝΟ ΤΟΥΡΝΟΥΑ ΤΗΣ ΠΑΡΕΑΣ'):
      found = re.findall(r'-?[\d.]+', live_stage.lettering(words, 14.5, 1.4, 8))
      wide, _, _, high, middle, foot = [float(number) for number in found]
      self.assertEqual(middle, live_stage.WIDTH / 2)
      self.assertAlmostEqual(foot, y, delta=0.1)
      self.assertGreater(high, 0)
      self.assertTrue(0 < 76 * wide * len(words) <= 8 * meter + 1, words)

  def test_the_stand_of_a_slam_is_as_high_as_it_has_to_be(self):
    """The city is behind it, so it has no more rows than whoever watches needs."""
    tops, seats = [], live_stage.seats()
    for people in (0, 1, live_stage.SEATS, live_stage.SEATS + 1, 5000):
      path, top = live_stage.terrace(people)
      rows = {move.split()[1].split('h')[0] for move in path.split('M')[1:]}
      tops.append((len(rows), top))
      last = min(max(people, 1), len(seats)) - 1
      self.assertLess(top, seats[last][1], people)
    self.assertEqual([rows for rows, _top in tops], [1, 1, 1, 2, live_stage.ROWS])
    self.assertEqual(len({top for _rows, top in tops}), live_stage.ROWS)

  def test_what_a_match_leaves_on_clay(self):
    def left(*whats):
      actions = [
        {'n': n + 1, 'kind': what[:-2], 'side': int(what[-1]), 'at': '2026-12-27T10:00:%02d' % n}
        for n, what in enumerate(whats)
      ]
      return live_stage.marks(live_score.replay(actions))

    self.assertEqual(left('serve-0'), ['', ''])
    # They stay where they are, and there are more of them all the time.
    few, more = left('serve-0', 'game-0'), left('serve-0', 'game-0', 'game-1', 'game-0')
    for half in (0, 1):
      self.assertTrue(few[half] and more[half].startswith(few[half]))
      self.assertGreater(len(more[half]), len(few[half]))
    # After the set they sweep.
    self.assertEqual(left('serve-0', *['game-0'] * 6), ['', ''])
    many = ''.join(left('serve-0', *['game-0', 'game-1'] * 6)).count('M')
    self.assertLessEqual(many, 96)

  def test_the_crown_sits_on_whoever_stands_there(self):
    found = live_stage.crown((-1.3, -11.3, 'won'))
    x, y, big = [float(number) for number in re.findall(r'-?[\d.]+', found)]
    spot = live_stage.place(-1.3, -11.3)
    self.assertAlmostEqual(x, spot[0], delta=1)
    self.assertTrue(0 < y < spot[1])
    self.assertGreater(big, 1)


if __name__ == '__main__':
  unittest.main()
