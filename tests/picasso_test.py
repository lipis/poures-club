"""The strokes of main/picasso.py and what cubist.ts does to somebody's drawing. The
second part needs node and `pnpm install`, as the site does."""

import json
import os
import re
import shutil
import subprocess
import sys
import unittest

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..')
sys.path.insert(0, os.path.join(ROOT, 'main'))

import picasso  # noqa: E402

LINE = re.compile(r'~?(-?\d+,-?\d+ )+-?\d+,-?\d+z?')


class PicassoTest(unittest.TestCase):
  def test_every_picture_has_the_same_strokes(self):
    names = sorted(stroke[0] for stroke in picasso.OURS)
    self.assertEqual(len(set(names)), picasso.STROKES)
    for title, strokes in picasso.PICTURES.items():
      with self.subTest(title):
        self.assertEqual(sorted(stroke[0] for stroke in strokes), names)
        for name, paint, *shape in strokes:
          self.assertIn(paint, picasso.PAINTS, name)
          lines = [part for part in shape if isinstance(part, str)]
          self.assertEqual(len(lines), 1 if isinstance(shape[0], int) else 2, name)
          for line in lines:
            self.assertRegex(line, LINE, name)
            spots = [int(number) for number in re.findall(r'-?\d+', line)]
            self.assertTrue(all(0 <= spot <= 600 for spot in spots), name)

  def test_his_way_has_the_same_paint_on_every_stroke(self):
    ours = {name: paint for name, paint, *_ in picasso.OURS}
    self.assertEqual({name: paint for name, paint, *_ in picasso.HIS}, ours)
    self.assertEqual(picasso.COLOURS, len(set(ours.values())))

  def test_every_stop_has_its_paint_and_its_pictures(self):
    for step in (*picasso.STORY, picasso.YELLOW):
      self.assertIn(step.paint, picasso.PAINTS)
      self.assertTrue(step.pictures)
      for title in step.pictures:
        self.assertIn(title, picasso.PICTURES)

  def test_his_whole_name(self):
    self.assertEqual(
      ' '.join(word for word, *_ in picasso.NAME),
      'Pablo Diego José Francisco de Paula Juan Nepomuceno María de los Remedios'
      ' Cipriano de la Santísima Trinidad Ruiz y Picasso',
    )
    words = [word for word, *_ in picasso.NAME]
    rooms = [picasso.ROOM[word] for word in words if word in picasso.ROOM]
    self.assertEqual(len(rooms), len(picasso.ROOM))
    self.assertEqual(rooms, sorted(rooms, reverse=True))  # less and less
    self.assertEqual(rooms[-1], 0)


@unittest.skipUnless(shutil.which('node'), 'needs node')
class CubistTest(unittest.TestCase):
  @classmethod
  def setUpClass(cls):
    told = subprocess.run(
      ['node', os.path.join(ROOT, 'tests', 'cubist.js')],
      capture_output=True,
      check=True,
      cwd=ROOT,
    )
    cls.answers = json.loads(told.stdout)

  def test_it_finds_the_faces(self):
    faces = {name: one['faces'] for name, one in self.answers.items()}
    self.assertEqual(
      faces,
      {'smiley': 1, 'couple': 2, 'bare': 1, 'house': 0, 'ball': 0, 'one': 0, 'dot': 0},
    )

  def test_nothing_is_added_and_nothing_is_lost(self):
    for name, one in self.answers.items():
      with self.subTest(name):
        self.assertEqual(one['kept'], one['drawn'])
        self.assertTrue(one['same'])  # every piece knows where it came from
        self.assertTrue(one['again'])  # and the same drawing comes out the same

  def test_all_of_it_is_on_the_canvas(self):
    for name, one in self.answers.items():
      with self.subTest(name):
        self.assertGreater(one['least'], 0)
        self.assertLess(one['most'], 600)


if __name__ == '__main__':
  unittest.main()
