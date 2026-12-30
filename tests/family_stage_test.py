"""The theatre (main/family_stage.py): the costumes, and what makes a play."""

import os
import re
import sys
import unittest

MAIN = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'main')
sys.path.insert(0, MAIN)

import family_stage  # noqa: E402
import i18n  # noqa: E402

ZOE, IVY = '11', '12'


def read(*path):
  with open(os.path.join(MAIN, *path), encoding='utf-8') as opened:
    return opened.read()


def play(*acts, title='Boo'):
  return {'title': title, 'acts': [{'set': key, 'lines': lines} for key, lines in acts]}


class FamilyStageTest(unittest.TestCase):
  def test_everybody_has_a_costume(self):
    first = [family_stage.costume_of('', place) for place in range(family_stage.STARS)]
    self.assertEqual(len({tuple(one.values()) for one in first}), family_stage.STARS)
    self.assertEqual(
      family_stage.costume_of('cat chef frog', 0), {'who': 'cat', 'what': 'chef', 'holds': 'frog'}
    )
    # Whatever isn't there any more is what they had at first.
    self.assertEqual(family_stage.costume_of('cat king', 1), first[1] | {'who': 'cat'})

  def test_only_what_is_in_the_wardrobe_is_worn(self):
    picked = {'who': 'cat', 'what': 'chef', 'holds': 'frog'}
    self.assertEqual(family_stage.worn(picked), 'cat chef frog')
    self.assertIsNone(family_stage.worn(picked | {'holds': 'cat'}))
    self.assertIsNone(family_stage.worn({'who': 'cat'}))

  def test_every_piece_is_drawn(self):
    drawn = read('templates', 'macro', 'family_stage.html')
    for pieces in family_stage.ROWS.values():
      for piece in pieces:
        self.assertEqual(drawn.count('id="s-%s"' % piece.key), 1, piece.key)
        self.assertIn(piece.name, i18n.EN)
    for piece in family_stage.WHO:
      self.assertEqual(drawn.count('id="s-%s-back"' % piece.key), 1, piece.key)

  def test_every_scene_is_drawn_and_has_a_way_into_the_next(self):
    drawn = read('templates', 'macro', 'family_sets.html')
    painted = read('static', 'src', 'style', 'family-show.css')
    for one in (*family_stage.SETS, family_stage.THEATRE):
      self.assertIn('# macro %s()' % one.key, drawn)
      self.assertIn("[data-set='%s']" % one.key, painted)
      self.assertIn(one.name, i18n.EN)
    for one in family_stage.SETS:
      # A phone sees 300 to each side.
      door = one.door
      self.assertTrue(-300 < door.x and door.x + door.wide < 300, one.key)
      self.assertTrue(-460 < door.y and door.y + door.tall < -200, one.key)
      for x, y in one.hides:
        self.assertTrue(-250 <= x <= 250 and -460 < y < 0, (one.key, x, y))
    self.assertEqual(len(set(family_stage.SEATS)), len(family_stage.SEATS))

  def test_every_dance_has_its_music_and_its_steps(self):
    heard = read('static', 'src', 'script', 'site', 'stage-sound.ts')
    music = re.search(r'export const MUSIC.*?= \{(.*?)\n\};', heard, re.S)[1]
    self.assertEqual(
      re.findall(r'^  (\w+): \[', music, re.M), [dance.key for dance in family_stage.DANCES]
    )
    steps = read('static', 'src', 'style', 'family-show.css')
    for dance in family_stage.DANCES:
      self.assertIn('.is-%s .act-cast' % dance.key, steps)

  def test_the_first_play_is_one_for_as_many_as_there_are(self):
    for many in range(1, family_stage.STARS + 1):
      stars = [str(n) for n in range(many)]
      first = family_stage.first_play(stars)
      self.assertEqual(family_stage.read(first, stars), first)
      self.assertEqual(family_stage.fit(first, stars), first)
      self.assertEqual(first['acts'][-1]['set'], family_stage.THEATRE.key)
    for _key, lines in family_stage.FIRST:
      for who, what in lines:
        self.assertTrue(who == family_stage.DANCE or what in i18n.EN, what)

  def test_a_play_is_only_lines_that_somebody_can_say(self):
    lines = [
      [ZOE, '  Boo!\n Boo! '],
      ['guest', 'Cheese?'],
      ['all', 'Bye!'],
      ['dance', 'tango'],
      ['dance', 'polka'],
      ['99', 'Who am I?'],
      [ZOE, '   '],
      [ZOE],
      'Boo',
      [ZOE, 5],
    ]
    read_back = family_stage.read(play(('sea', lines), ('theatre', [])), [ZOE, IVY])
    self.assertEqual(
      read_back['acts'][0]['lines'],
      [[ZOE, 'Boo! Boo!'], ['guest', 'Cheese?'], ['all', 'Bye!'], ['dance', 'tango']],
    )

  def test_a_play_ends_in_the_theatre(self):
    ends = lambda *acts: [
      act['set'] for act in family_stage.read(play(*[(key, []) for key in acts]), [ZOE])['acts']
    ]
    self.assertEqual(ends('sea'), ['sea', 'theatre'])
    self.assertEqual(ends('theatre', 'sea', 'moon'), ['sea', 'moon', 'theatre'])
    self.assertEqual(ends('sea', 'sea'), ['sea', 'sea', 'theatre'])
    self.assertEqual(len(ends(*['sea'] * 20)), family_stage.ACTS + 1)
    for wrong in (
      None,
      [],
      {},
      {'acts': 'sea'},
      play(),
      play(('theatre', [])),
      play(('nowhere', [])),
      play(('sea', 'Boo')),
      {'acts': ['sea']},
    ):
      self.assertIsNone(family_stage.read(wrong, [ZOE]), wrong)

  def test_a_play_is_as_long_as_it_fits(self):
    long = play(('sea', [[ZOE, 'a' * 500]] * 40), title='b' * 200)
    read_back = family_stage.read(long, [ZOE])
    self.assertEqual(len(read_back['title']), family_stage.TITLE)
    self.assertEqual(len(read_back['acts'][0]['lines']), family_stage.LINES)
    self.assertEqual(len(read_back['acts'][0]['lines'][0][1]), family_stage.SAID)
    self.assertEqual(
      family_stage.read(play(('sea', []), title=' '), [ZOE])['title'], family_stage.FIRST_TITLE
    )

  def test_the_page_has_the_same_limits(self):
    script = read('static', 'src', 'script', 'site', 'family-stage.ts')
    most = re.search(r'const MOST = \{acts: (\d+), lines: (\d+)\}', script)
    self.assertEqual((int(most[1]), int(most[2])), (family_stage.ACTS, family_stage.LINES))

  def test_whoever_has_left_leaves_their_lines_to_the_first(self):
    lines = [[ZOE, 'Boo!'], [IVY, 'Eek!'], ['guest', 'Cheese?'], ['dance', 'wild']]
    fits = family_stage.fit(play(('sea', lines)), [IVY])
    self.assertEqual(
      fits['acts'][0]['lines'],
      [[IVY, 'Boo!'], [IVY, 'Eek!'], ['guest', 'Cheese?'], ['dance', 'wild']],
    )


if __name__ == '__main__':
  unittest.main()
