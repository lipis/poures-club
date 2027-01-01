"""The match under construction (main/virtual_match.py): that it is tennis. How it gets on the screen
is in app_test.py."""

import json
import os
import shutil
import subprocess
import sys
import unittest

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..')
sys.path.insert(0, os.path.join(ROOT, 'main'))

import live_score  # noqa: E402
from live_stage import BASELINE  # noqa: E402
from live_stage import NET_MIDDLE  # noqa: E402
from live_stage import SERVICE  # noqa: E402
from live_stage import SINGLES  # noqa: E402
import virtual_match  # noqa: E402

IN = 0.06  # meters: a ball on the line


def look(score):
  return {
    'sets': len(score.sets),
    'games': list(score.games),
    'points': list(score.points),
    'serving': score.serving,
    'left': score.left,
    'ad': score.ad_court,
  }


class VirtualMatchTest(unittest.TestCase):
  @classmethod
  def setUpClass(cls):
    cls.matches = [virtual_match.play(seed, look) for seed in virtual_match.MATCHES]
    cls.points = [one for _score, scenes in cls.matches for one in scenes if one['kind'] == 'point']

  def test_every_one_of_them_is_worth_it(self):
    for seed, (score, scenes) in zip(virtual_match.MATCHES, self.matches):
      self.assertTrue(virtual_match.is_good(score, scenes), 'find another seed than %d' % seed)
    self.assertEqual({score.winner for score, _scenes in self.matches}, {0, 1})
    self.assertTrue(any(one['tiebreak'] for score, _ in self.matches for one in score.sets))

  def test_it_is_the_same_for_everybody_and_another_one_tomorrow(self):
    of = virtual_match.of_the_day
    self.assertEqual(of(20, look)[1], of(20, look)[1])
    self.assertNotEqual(of(20, look)[1], of(21, look)[1])

  def test_the_ball_never_jumps(self):
    for point in self.points:
      for before, after in zip(point['legs'], point['legs'][1:]):
        gap = after[0] - before[0] - before[1]
        self.assertGreater(gap, -0.001)
        # Only the serve begins with the ball in a hand.
        if gap < 0.001 and after[4] != 1.2:
          for was, now in zip(before[5:], after[2:5]):
            self.assertAlmostEqual(was, now, delta=0.06)

  def test_a_serve_goes_over_the_net_and_into_the_box_across(self):
    for point in self.points:
      board, server = point['board'], point['server']
      self.assertEqual(server, board['serving'])
      end = -1 if server == board['left'] else 1
      if point['how'] == 'doubles':
        self.assertEqual(point['wins'], 1 - server)
        continue
      # The last one that somebody served, and it was in.
      when = [at for at, _side, how in point['hits'] if how == 'serve'][-1]
      [leg] = [leg for leg in point['legs'] if abs(leg[0] - when) < 0.001]
      _at, lasts, x0, y0, z0, x1, y1, z1 = leg
      side = 1 if (end < 0) != board['ad'] else -1  # of the picture, that they stand on
      self.assertGreater(x0 * side, 0)
      self.assertGreater(y0 * end, 0)
      self.assertGreater(-x1 * side, 0)
      self.assertLess(abs(x1), SINGLES + IN)
      self.assertTrue(0 < -y1 * end < SERVICE)
      high = virtual_match.flight(z0, z1, lasts, y0 / (y0 - y1))
      self.assertGreater(high, NET_MIDDLE)

  def test_they_hit_it_from_as_far_as_their_racket_goes(self):
    for point in self.points:
      for at, side, how in point['hits']:
        [ball] = [leg[2:4] for leg in point['legs'] if abs(leg[0] - at) < 0.001]
        # Everybody is at the end of a step when they hit it, and whoever serves hasn't begun to run.
        [spot] = [step[1:] for step in point['runs'][side] if abs(step[0] - at) < 0.001]
        self.assertLess(virtual_match.dist(ball, spot), virtual_match.REACH + 0.1, how)

  def test_whoever_wins_a_point_has_won_it_on_the_court(self):
    hows = set()
    for point in self.points:
      hows.add(point['how'])
      last = point['hits'][-1][1]  # who hit it last
      bounces = [leg[5:7] for leg in point['legs'] if leg[7] == 0]
      if point['how'] in ('aces', 'winners'):
        self.assertEqual(point['wins'], last)
      else:
        self.assertEqual(point['wins'], 1 - last)
      if point['how'] in ('forced', 'unforced'):
        # On their own side, or behind a line.
        x, y = bounces[-2]
        is_out = abs(x) > SINGLES + IN or abs(y) > BASELINE + IN
        hit = next(leg for leg in point['legs'] if abs(leg[0] - point['hits'][-1][0]) < 0.001)
        self.assertTrue(is_out or hit[3] * y > 0, point)
      self.assertEqual(point['shots'] == 1, point['how'] in ('aces', 'doubles'))
    self.assertEqual(hows, {'aces', 'doubles', 'winners', 'forced', 'unforced'})

  def test_nobody_flies_and_they_play_from_their_own_side(self):
    for point in self.points:
      near = point['board']['left']
      for side, steps in enumerate(point['runs']):
        for (at, x, y), (then, x1, y1) in zip(steps[1:], steps[2:]):
          self.assertGreater(then, at)
          self.assertLess(virtual_match.dist((x, y), (x1, y1)) / (then - at), 6)
          self.assertGreater(y1 * (-1 if side == near else 1), 0)

  def test_they_walk_from_where_they_are(self):
    for _score, scenes in self.matches:
      for before, after in zip(scenes, scenes[1:]):
        for was, now in zip(before['runs'], after['runs']):
          self.assertEqual(list(was[-1][1:]), list(now[0][1:]))
        for steps in before['runs']:
          self.assertLessEqual(steps[-1][0], before['lasts'])

  def test_the_numbers_come_when_they_change_ends(self):
    for score, scenes in self.matches:
      for scene in scenes:
        games = sum(scene['board']['games'])
        names = [name for name, _rows, _at in scene.get('pages', ())]
        if scene['kind'] == 'break' and names[0] == 'set':
          self.assertEqual(names, ['set', 'set-stats', 'serve'])
        elif scene['kind'] == 'break':
          self.assertEqual((games % 2, len(names)), (1, 1))
          # Nobody sits down after the first game of a set.
          self.assertGreater(games, 1)
        for name, _rows, at in scene.get('pages', ()):
          self.assertLess(at + virtual_match.PAGE - 0.01, scene['lasts'], name)
      [(_match, _none, _at), (_serve, serve, _at), (_rally, rally, _at)] = scenes[-1]['pages']
      points = [one for one in scenes if one['kind'] == 'point']
      numbers = {key: values for key, values, _of in [*serve, *rally]}
      for how in ('aces', 'winners'):
        won = [len([1 for one in points if (one['how'], one['wins']) == (how, s)]) for s in (0, 1)]
        self.assertEqual(numbers[how], won)
      self.assertEqual(numbers['points_won'], score.count['points'])
      self.assertEqual(sum(numbers['points_won']), len(points))

  @unittest.skipUnless(shutil.which('node'), 'needs node')
  def test_the_screen_has_the_ball_where_it_is(self):
    point = next(one for one in self.points if one['shots'] > 4)
    asked, wanted = [], []
    for leg in point['legs'][-8:]:
      at = leg[0] + leg[1] * 0.4
      asked.append([point['legs'], point['runs'][0], at])
      wanted.append(
        [
          leg[2] + (leg[5] - leg[2]) * 0.4,
          leg[3] + (leg[6] - leg[3]) * 0.4,
          max(0, virtual_match.flight(leg[4], leg[7], leg[1], 0.4)),
        ]
      )
    when, x, y = point['runs'][0][-1]
    asked.append([point['legs'], point['runs'][0], when + 1])
    done = subprocess.run(
      ['node', os.path.join(ROOT, 'tests', 'virtual_match.js'), json.dumps(asked)],
      capture_output=True,
      cwd=ROOT,
      text=True,
      timeout=60,
    )
    self.assertEqual(done.returncode, 0, done.stderr)
    found = json.loads(done.stdout)
    for one, ball in zip(found, wanted):
      for got, want in zip(one['ball'], ball):
        self.assertAlmostEqual(got, want, places=6)
    self.assertEqual(found[-1]['player'], [x, y])

  def test_the_rules_are_those_of_any_match(self):
    for score, _scenes in self.matches:
      self.assertEqual(sorted(score.sets_won), [0, live_score.SETS])
      for one in score.sets:
        self.assertIsNotNone(live_score.set_winner(one['games']))


if __name__ == '__main__':
  unittest.main()
