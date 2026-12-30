"""The tennis profile (tennis_profile.py): what a player can pick, the numbers next to each
other and the notebook of the coach. The page itself is in app_test.py."""

import os
import sys
import unittest
from collections import namedtuple
from datetime import date
from datetime import timedelta

# config reads this once, when it is first imported: see tests/app_test.py.
os.environ['POURES_TESTING'] = '1'
MAIN = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'main')
sys.path.insert(0, MAIN)

import flags  # noqa: E402
import i18n  # noqa: E402
import tennis_profile  # noqa: E402

TODAY = date(2026, 12, 28)
Played = namedtuple('Played', 'date surface opponent_key result won lost elo_diff gap')


def one(score, surface='clay', rival='kei', day=0, elo=10, gap=-50):
  """A match: '2-1' is a win. day: how many days ago."""
  won, lost = map(int, score.split('-'))
  result = 'win' if won > lost else 'loss' if won < lost else 'draw'
  day = None if day is None else TODAY - timedelta(day)
  return Played(day, surface, rival, result, won, lost, elo if won >= lost else -elo, gap)


def told(played, chances=(), today=TODAY):
  """The notebook, as somebody reads it but for the names."""
  notes = tennis_profile.notes(played, today, dict(chances))
  return [(note.text.format(name=note.rival, **note.values), note.advice) for note in notes]


def many_notes():
  """One of each kind."""
  played = [one('2-0', day=20)] + [one('2-0', rival='kei')] * 4
  played += [one('0-2', 'grass', 'pat')] * 5 + [one('2-1', 'hard'), one('1-2', 'hard')] * 4
  return tennis_profile.notes(played, TODAY, {'kei': 0.3, 'pat': 0.7})


class PicksTest(unittest.TestCase):
  def test_what_can_be_picked(self):
    self.assertEqual(tennis_profile.clean('hand', 'left'), 'left')
    self.assertEqual(tennis_profile.clean('backhand', 'one'), 'one')
    self.assertEqual(tennis_profile.clean('shot', 'moan'), 'moan')
    # Any flag in the world, and the club's own.
    for flag in ('ar', 'gb-eng', flags.OURS):
      self.assertEqual(tennis_profile.clean('flag', flag), flag)
    for name, value in (
      ('hand', 'one'),
      ('backhand', 'left'),
      ('shot', 'tweener'),
      ('flag', 'narnia'),
      ('flag', ''),
      ('hand', ''),
    ):
      self.assertEqual(tennis_profile.clean(name, value), '')

  def test_every_pick_has_its_words(self):
    for picks in tennis_profile.PICKS.values():
      self.assertEqual(len({pick.key for pick in picks}), len(picks))
      for pick in picks:
        for text in (pick.name, pick.says):
          for words in (i18n.EN, i18n.ES, i18n.DA):
            self.assertIn(text, words)
    self.assertEqual(tennis_profile.pick_of('hand', 'left').says, 'Αριστερόχειρας')
    self.assertIsNone(tennis_profile.pick_of('hand', ''))

  def test_every_icon_is_there(self):
    icons = os.path.join(MAIN, '..', 'node_modules', 'bootstrap-icons', 'icons')
    if not os.path.isdir(icons):
      self.skipTest('no node_modules')
    names = [pick.icon for picks in tennis_profile.PICKS.values() for pick in picks]
    names += [note.icon for note in many_notes()]
    for name in names:
      self.assertTrue(os.path.isfile(os.path.join(icons, name + '.svg')), name)

  def test_every_place_has_its_picture(self):
    for folder, end in (('static/img/camps', '.svg'), ('og/camps', '.jpg')):
      there = set(os.listdir(os.path.join(MAIN, folder)))
      self.assertEqual(there, {camp.key + end for camp in tennis_profile.CAMPS})

  def test_the_first_flags_are_there(self):
    self.assertEqual(tennis_profile.FIRST[0], flags.OURS)
    self.assertEqual(len(set(tennis_profile.FIRST)), len(tennis_profile.FIRST))
    for key in tennis_profile.FIRST:
      self.assertTrue(flags.name_of(key), key)
      self.assertTrue(flags.emoji(key), key)


class NumbersTest(unittest.TestCase):
  def test_tally(self):
    some = tennis_profile.tally([one('2-0'), one('2-1'), one('1-1'), one('0-2')])
    self.assertEqual(some, (2, 1, 1))
    self.assertEqual((some.played, some.share), (4, 50))
    self.assertEqual(tennis_profile.tally([]).share, 0)

  def test_the_last_set(self):
    for score, is_late in (
      ('2-1', True),
      ('1-2', True),
      ('3-2', True),
      ('2-0', False),
      ('1-0', False),
      ('1-1', False),
      ('3-1', False),
    ):
      self.assertEqual(tennis_profile.is_decided_late(one(score)), is_late, score)

  def test_this_year_next_to_all_of_them(self):
    played = [
      one('2-0', 'hard', day=1),
      one('1-2', 'hard', day=2, gap=80),
      one('2-0', 'clay', 'lefty', day=400),
      one('0-2', 'hard', day=500),
      one('2-1', 'clay', day=None),  # nobody remembers when
    ]
    lines = tennis_profile.win_loss(played, 2026, {'lefty'})
    self.assertEqual(
      lines,
      [
        ('all', (1, 0, 1), (3, 0, 2)),
        ('hard', (1, 0, 1), (1, 0, 2)),  # the one they play the most comes first
        ('clay', (0, 0, 0), (2, 0, 0)),
        ('late', (0, 0, 1), (1, 0, 1)),
        ('underdog', (0, 0, 1), (0, 0, 1)),
        ('lefty', (0, 0, 0), (1, 0, 0)),
      ],
    )
    # What never happened has no line: no grass above, and nothing here.
    self.assertEqual(tennis_profile.win_loss([], 2026), [])

  def test_best_surface(self):
    self.assertIsNone(tennis_profile.best_surface([one('2-0'), one('2-0')]))
    played = [one('2-0', 'grass')] + [one('2-1', 'hard')] * 3 + [one('0-2')] * 3 + [one('2-0')] * 2
    self.assertEqual(tennis_profile.best_surface(played), 'hard')

  def test_rivals(self):
    played = [one('2-0', rival='kei', day=3), one('1-2', rival='pat', day=5)]
    played += [one('2-1', rival='pat', day=9), one('1-1', rival='pat', day=12)]
    pat, kei = tennis_profile.rivals(played)
    self.assertEqual((pat.key, pat.tally, pat.sets, pat.elo), ('pat', (1, 1, 1), (4, 4), 10))
    self.assertEqual(pat.last, TODAY - timedelta(5))
    self.assertEqual((kei.key, kei.tally), ('kei', (1, 0, 0)))


class NotebookTest(unittest.TestCase):
  def test_a_few_matches_say_nothing(self):
    self.assertEqual(told([]), [])
    self.assertEqual(told([one('2-1'), one('0-2')], {'kei': 0.5}), [])

  def test_better_and_worse_than_the_elo(self):
    played = [one('2-0', rival='kei')] * 4 + [one('0-2', rival='pat')] * 4
    texts = [text for text, _advice in told(played, {'kei': 0.4, 'pat': 0.6})]
    self.assertIn('kei: 4–0, καλύτερα απ’ όσο λέει το Elo.', texts)
    self.assertIn('pat: 0–4, χειρότερα απ’ όσο λέει το Elo.', texts)
    # As the Elo has it, there is nothing to say, and about whoever isn't on the ranking
    # nobody knows.
    even = [one('2-1', rival='kei'), one('1-2', rival='kei')] * 3
    self.assertFalse([text for text, _ in told(even, {'kei': 0.5}) if 'kei' in text])
    self.assertFalse([text for text, _ in told(played) if 'kei' in text or 'pat' in text])

  def test_once_is_an_accident(self):
    met = tennis_profile.rivals([one('0-2', rival='pat')])
    self.assertEqual(tennis_profile.edges(met, {'pat': 0.9}), [])

  def test_form(self):
    for won, advice in ((9, 'Μην αλλάξεις τίποτα'), (5, 'Μισά μισά'), (2, 'από το σερβίς')):
      played = [one('2-0', gap=0)] * won + [one('0-2', gap=0)] * (10 - won)
      text, says = told(played)[0]
      self.assertEqual(text, 'Νίκες στους τελευταίους 10: %d.' % won)
      self.assertIn(advice, says)

  def test_surfaces(self):
    played = [one('2-0', 'clay')] * 4 + [one('0-2', 'clay')] + [one('0-2', 'hard')] * 5
    self.assertIn(('clay 80%, hard 0%.', 'Το γήπεδο το κλείνεις εσύ.'), told(played))
    same = [one('2-0', 'clay')] * 5 + [one('2-0', 'hard')] * 5
    self.assertFalse([text for text, _ in told(same) if '%' in text])

  def test_the_last_set_and_after_a_loss(self):
    good = dict(told([one('2-1')] * 6))
    self.assertIn('Αντέχει', good['Στο τελευταίο σετ: 6–0.'])
    bad = dict(told([one('1-2')] * 6))
    self.assertIn('μπίρες', bad['Στο τελευταίο σετ: 0–6.'])
    self.assertIn('παγωτό', bad['Μετά από ήττα: 0–5.'])
    bounces = dict(told([one('2-0'), one('0-2')] * 5))
    self.assertIn('θαύματα', bounces['Μετά από ήττα: 5–0.'])

  def test_whoever_rests_for_long_hears_it_first(self):
    played = [one('2-0', day=20)] * 6
    self.assertEqual(told(played)[0], ('20 μέρες χωρίς αγώνα.', 'Πάρε τηλέφωνο.'))
    self.assertNotIn('Πάρε τηλέφωνο.', dict(told([one('2-0', day=13)] * 6)).values())
    # A match with no day says nothing about it.
    self.assertNotIn('Πάρε τηλέφωνο.', dict(told([one('2-0', day=None)] * 6)).values())

  def test_every_line_has_its_words(self):
    """In the four languages, with the same values in them."""
    notes = many_notes()
    self.assertEqual(len({note.icon for note in notes}), 7)
    for note in notes:
      for words in (i18n.EN, i18n.ES, i18n.DA):
        self.assertIn(note.advice, words)
        if note.icon != 'layers':  # the names of two surfaces and nothing to translate
          self.assertTrue(words[note.text].format(name='x', **note.values))


Person = namedtuple('Person', 'key elo')


class CourtsTest(unittest.TestCase):
  """What whoever runs the tennis of the Academy sees (control/academy.py)."""

  def kinds(self, played):
    return [kind.key for kind in tennis_profile.kinds(played)]

  def test_a_player_in_a_word_or_two(self):
    loss, win = one('0-2', day=9), one('2-0', day=9)
    many = [loss, win] * 6
    self.assertEqual(self.kinds([]), ['new'])
    self.assertEqual(self.kinds(many), ['all'])
    self.assertEqual(self.kinds([win] * 8 + many), ['hot', 'all'])
    # Half of those against somebody better than them is a lot.
    self.assertEqual(self.kinds([one('2-0', gap=80), one('0-2', gap=80)] * 6), ['giants'])
    self.assertEqual(self.kinds([one('2-1'), one('2-1'), one('1-2'), one('0-2')] * 4), ['steel'])
    # Where they win, once there are enough of both to tell.
    clay = [loss, win, win] * 4
    grass = [one(score, 'grass', day=9) for score in ('0-2', '0-2', '2-0')] * 4
    self.assertEqual(self.kinds(clay + grass), ['clay'])
    self.assertEqual(self.kinds(clay + grass[:2]), ['all'])

  def test_every_kind_has_its_words(self):
    for kind in tennis_profile.KINDS.values():
      for words in (i18n.EN, i18n.ES, i18n.DA):
        self.assertIn(kind.name, words)

  def test_who_should_play_next(self):
    ann, _ben, _cid, dan = people = [
      Person(key, elo) for key, elo in (('ann', 1600), ('ben', 1590), ('cid', 1500), ('dan', 1495))
    ]

    def next_two(ranked=people, **played_by):
      found = tennis_profile.overdue(ranked, played_by, TODAY)
      return found and (found.one.key, found.two.key, found.gap, found.days)

    # The closest two who have never met, or not for a month.
    lately = {name: [one('2-0', rival='somebody', day=3)] for name in ('ann', 'ben', 'cid', 'dan')}
    self.assertEqual(next_two(**lately), ('cid', 'dan', 5, None))
    self.assertIsNone(next_two([ann], **lately))
    self.assertIsNone(next_two([]))
    met = {'cid': [one('2-0', rival='dan', day=3)], 'dan': [one('0-2', rival='cid', day=3)]}
    self.assertEqual(next_two(**{**lately, **met}), ('ann', 'ben', 10, None))
    met = {
      'cid': [one('2-0', day=3), one('2-0', rival='dan', day=31)],
      'dan': [one('0-2', rival='cid', day=31)],
    }
    self.assertEqual(next_two(**{**lately, **met}), ('cid', 'dan', 5, 31))
    self.assertEqual(next_two([ann, dan], **lately), ('ann', 'dan', 105, None))


if __name__ == '__main__':
  unittest.main()
