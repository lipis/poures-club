"""Which animal is whoever runs or rides, and what the guide says about it (main/animals.py). The
pages are in app_test.py."""

from datetime import date
from datetime import timedelta
import os
import random
import re
import sys
import unittest
import zipfile

# config reads this once, when it is first imported: see tests/app_test.py.
os.environ['POURES_TESTING'] = '1'
MAIN = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'main')
sys.path.insert(0, MAIN)

import animals  # noqa: E402
import coach  # noqa: E402
from coach import CLIMB  # noqa: E402
from coach import FAR_RIDE  # noqa: E402
from coach import FAR_RUN  # noqa: E402
from coach import FIVE_K  # noqa: E402
from coach import FORTY_K  # noqa: E402
from coach import HALF  # noqa: E402
from coach import MARATHON  # noqa: E402
from coach import TEN_K  # noqa: E402
import garmin_club  # noqa: E402
import i18n  # noqa: E402

TODAY = date(2026, 12, 30)
KM = animals.KM


def athlete(records, km=None, log=None):
  """records: {type_id: (value, days ago)}, or (value, days ago, True) for a race."""
  rows = {}
  for type_id, (value, days, *race) in records.items():
    when = TODAY - timedelta(days) if days is not None else None
    rows[type_id] = coach.Record(value, when, bool(race))
  return coach.Athlete(rows, km, log)


# One of each, by the animal that they are when they are alone.
ONE_OF_EACH = {
  'wolf': athlete({FAR_RUN: (84000, 900), TEN_K: (2700, 900)}),
  'goat': athlete({FAR_RUN: (30000, 900)}, log=coach.Log(90, 0, 31.4, {})),
  'eagle': athlete({CLIMB: (3900, 900), FAR_RIDE: (180000, 900)}),
  'horse': athlete({FIVE_K: (1500, 900, True), TEN_K: (3100, 900, True), HALF: (7000, 900, True)}),
  'husky': athlete({FORTY_K: (3500, 900), FAR_RIDE: (90000, 900)}),
  'phoenix': athlete({TEN_K: (3600, 5000), FIVE_K: (1700, 40), HALF: (7600, 20)}),
  'foal': athlete({FIVE_K: (1700, 40), TEN_K: (3600, 30), FAR_RUN: (12000, 30)}),
  'centaur': athlete({FAR_RUN: (43000, 900), FAR_RIDE: (155000, 900)}),
  'antelope': athlete({FIVE_K: (1105, 900)}),
  'cheetah': athlete({KM: (200, 900), TEN_K: (3100, 900)}),
  'swallow': athlete({FAR_RIDE: (300000, 900)}),
  'fox': athlete({FIVE_K: (1220, 900)}, km=4000),
  'octopus': athlete(
    {
      KM: (300, 900),
      2: (500, 900),
      FIVE_K: (1700, 900),
      TEN_K: (3500, 900),
      HALF: (7700, 900),
      MARATHON: (16500, 900),
      FAR_RUN: (42200, 900),
      FAR_RIDE: (60000, 900),
      CLIMB: (700, 900),
      FORTY_K: (5400, 900),
    }
  ),
  'dragon': athlete({FIVE_K: (1700, 6500)}),
  'tortoise': athlete({FIVE_K: (1800, 900)}, km=900),
  'hedgehog': athlete({FIVE_K: (1800, 900)}),
}
NOBODY = athlete({})


def somebody(dice):
  """Anybody at all, with one record or more."""
  runs, rides = garmin_club.RECORDS.values()
  sides = dice.choice(([runs], [rides], [runs, rides]))
  ids = [type_id for records in sides for type_id, *_rest in records]
  worth, records = dice.uniform(28, 62), {}
  for type_id in dice.sample(ids, dice.randint(1, len(ids))):
    if type_id in (KM, 2, FIVE_K, TEN_K, HALF, MARATHON):
      value = coach.seconds_for(worth, garmin_club.LENGTHS[type_id])
    else:
      least, most = {
        FAR_RUN: (4000, 100000),
        FAR_RIDE: (15000, 260000),
        CLIMB: (100, 4000),
        FORTY_K: (3500, 7200),
      }[type_id]
      value = dice.uniform(least, most)
    days = dice.choice((None, dice.randint(1, 700), dice.randint(700, 6000)))
    records[type_id] = (value, days, *[True] * (dice.random() < 0.2))
  km = dice.choice((None, dice.randint(200, 70000)))
  log = coach.Log(90, 20, dice.uniform(5, 40), {}) if dice.random() < 0.1 else None
  return athlete(records, km, log)


def crowd_of(count, seed):
  dice = random.Random(seed)
  return [somebody(dice) for _ in range(count)]


def keys(people):
  return [claim.animal.key for claim in animals.pick(people, TODAY)]


class PickTest(unittest.TestCase):
  def test_there_is_something_that_makes_each_of_them(self):
    self.assertEqual(ONE_OF_EACH.keys(), animals.ANIMALS.keys())
    for key, who in ONE_OF_EACH.items():
      self.assertEqual(keys([who]), [key])

  def test_no_two_of_us_are_the_same(self):
    everybody = list(ONE_OF_EACH.values())
    self.assertEqual(sorted(keys(everybody)), sorted(animals.ANIMALS))
    for seed in range(120):
      some = crowd_of(16, seed)
      self.assertEqual(len(set(keys(some))), 16, seed)
    # Of more than that some have to share, two at a time.
    many = keys(crowd_of(24, 1))
    self.assertEqual({many.count(key) for key in animals.ANIMALS}, {1, 2})

  def test_whoever_goes_further_gets_it(self):
    wolf = ONE_OF_EACH['wolf']
    rival = athlete({FAR_RUN: (61000, 900), TEN_K: (2700, 900)})
    before = keys([rival, wolf])
    self.assertEqual((before[1], before[0] != 'wolf'), ('wolf', True))
    further = athlete({FAR_RUN: (99000, 5), TEN_K: (2700, 900)})
    after = keys([further, wolf])
    self.assertEqual((after[0], after[1] != 'wolf'), ('wolf', True))
    # What is true of somebody comes before what they are only on the way to.
    claims = animals.claims(rival, TODAY)
    fits = [claim.fit for claim in claims]
    self.assertEqual(fits, sorted(fits, reverse=True))
    self.assertEqual([claim.animal.key for claim in claims][-1], 'swallow')  # nothing on wheels

  def test_it_is_the_same_every_time(self):
    some = crowd_of(9, 5)
    self.assertEqual(keys(some), keys(some))

  def test_whoever_shows_nothing_is_an_egg(self):
    self.assertEqual(animals.claims(NOBODY, TODAY), [])
    picked = animals.pick([NOBODY, ONE_OF_EACH['wolf'], NOBODY], TODAY)
    self.assertEqual([claim and claim.animal.key for claim in picked], [None, 'wolf', None])
    self.assertNotIn('egg', animals.ANIMALS)

  def test_the_reason_is_theirs(self):
    for key, says in (
      ('wolf', '84'),
      ('goat', '31'),
      ('phoenix', '13'),  # years without one
      ('horse', '3'),
      ('dragon', '2009'),
    ):
      claim = animals.claims(ONE_OF_EACH[key], TODAY)[0]
      values = [str(getattr(value, 'value', value))[: len(says)] for value in claim.values.values()]
      self.assertIn(says, values, key)


class GuideTest(unittest.TestCase):
  def of(self, who, key='wolf'):
    return {fact.name: fact for fact in animals.guide(who, animals.ANIMALS[key])}

  def test_only_what_is_known(self):
    self.assertEqual(list(self.of(NOBODY)), ['Τι τρώει'])
    self.assertEqual(len(self.of(ONE_OF_EACH['octopus'])), 6)
    self.assertNotIn('Στο κοντέρ', self.of(ONE_OF_EACH['octopus']))
    self.assertIn('Στο κοντέρ', self.of(ONE_OF_EACH['tortoise']))

  def test_how_fast_that_is(self):
    fast = lambda seconds: self.of(athlete({FIVE_K: (seconds, 900)}))['Πόσο γρήγορα πάει']
    # 5 km in 20 minutes are 15 an hour, and a chicken does 14.
    self.assertEqual(fast(1200).values, {'speed': 15})
    self.assertIn('κότα', fast(1200).more)
    self.assertIn('χελώνα', fast(1300).more)
    self.assertIn('γουρούνι', fast(1000).more)
    # Nobody is told that they are faster than something faster.
    for least, text in animals.FASTER_THAN[1:]:
      self.assertGreater(least, float(re.search(r'\d+', text)[0]) - 0.01, text)

  def test_how_far_that_is(self):
    far = lambda km: self.of(athlete({FIVE_K: (1200, 900)}, km=km))['Στο κοντέρ'].more
    self.assertIn('δύσκολο', far(12))
    self.assertIn('Αθήνα', far(900))
    self.assertIn('Τόκιο', far(9400))
    self.assertIn('γύρο της Γης', far(45000))
    for steps in (animals.AS_FAR_AS, animals.FASTER_THAN):
      self.assertEqual(steps, sorted(steps))
      self.assertEqual(steps[0][0], 0)

  def test_the_season_and_the_last_time(self):
    # Three in July and one in January.
    records = {FIVE_K: (1200, 170), TEN_K: (2600, 165), HALF: (6000, 160), MARATHON: (13000, 340)}
    facts = self.of(athlete(records))
    self.assertEqual(facts['Εποχή'].values, {'what': 'Καλοκαίρι', 'n': 3, 'all': 4})
    self.assertEqual(facts['Τελευταία εμφάνιση'].values['date'], TODAY - timedelta(160))
    self.assertIn('{what} σε {shown}', facts['Τελευταία εμφάνιση'].text)
    records[TEN_K] = (2600, 335)
    self.assertEqual(self.of(athlete(records))['Εποχή'].values, {})  # as many as in the other
    del records[HALF]
    self.assertNotIn('Εποχή', self.of(athlete(records)))
    # A record can have no date at all.
    self.assertNotIn('Τελευταία εμφάνιση', self.of(athlete({FIVE_K: (1200, None)})))
    self.assertEqual(keys([athlete({FIVE_K: (1200, None)})]), ['antelope'])


class RivalTest(unittest.TestCase):
  def boards(self, values):
    member = lambda name: type('Member', (), {'key': name})
    return {
      club: [
        {'rows': [{'member': member(who), 'value': value} for who, value in values.get(key, ())]}
        for _id, key, _name, _kind in records
      ]
      for club, records in garmin_club.RECORDS.items()
    }

  def test_whoever_is_the_closest(self):
    boards = self.boards(
      {
        '5k': [('ana', 1200), ('ben', 1230), ('cid', 1500)],
        'half': [('ben', 6000), ('ana', 6012)],
        'farthest': [('cid', 50000), ('ana', 49999)],  # they were never side by side
      }
    )
    found = lambda name: animals.rival(boards, name)
    self.assertEqual(
      (found('ana').type_id, found('ana').member.key, found('ana').seconds), (HALF, 'ben', 12)
    )
    self.assertEqual(found('ben').member.key, 'ana')
    self.assertIsNone(found('cid'))  # too far apart to see each other
    self.assertIsNone(found('dan'))
    same = self.boards({'5k': [('ana', 1200), ('ben', 1200)]})
    self.assertEqual(animals.rival(same, 'ben').seconds, 0)


class DrawingsTest(unittest.TestCase):
  def test_everybody_is_drawn_and_lives_somewhere(self):
    wanted = {*animals.ANIMALS, animals.EGG.key}
    for name in ('animal', 'scene'):
      path = os.path.join(MAIN, 'templates', 'macro', 'athlete_%s.html' % name)
      with open(path, encoding='utf-8') as lines:
        macros = set(re.findall(r'^# macro (\w+)\(', lines.read(), flags=re.M))
      self.assertEqual(wanted - macros, set(), name)
    with zipfile.ZipFile(os.path.join(MAIN, 'og', 'animals.zip')) as pictures:
      self.assertEqual({name.rpartition('.')[0] for name in pictures.namelist()}, wanted | {'herd'})

  def test_every_icon_is_there(self):
    icons = os.path.join(MAIN, '..', 'node_modules', 'bootstrap-icons', 'icons')
    if not os.path.isdir(icons):
      self.skipTest('no node_modules')
    names = {
      fact.icon
      for key, who in ONE_OF_EACH.items()
      for fact in animals.guide(who, animals.ANIMALS[key])
    }
    self.assertEqual(
      [name for name in names if not os.path.exists(os.path.join(icons, name + '.svg'))], []
    )


class WordsTest(unittest.TestCase):
  def test_every_text_is_in_every_language(self):
    texts = {text for steps in (animals.FASTER_THAN, animals.AS_FAR_AS) for _least, text in steps}
    texts |= {*animals.LIVES.values(), *animals.SEASONS}
    self.assertEqual(animals.LIVES.keys(), coach.KINDS.keys())
    latin = set()
    for animal in (*animals.ANIMALS.values(), animals.EGG):
      texts |= {animal.name, animal.line, animal.eats}
      self.assertTrue(animal.latin.startswith('Patata '))
      latin.add(animal.latin)
    self.assertEqual(len(latin), len(animals.ANIMALS) + 1)
    for who in [*ONE_OF_EACH.values(), *crowd_of(200, 3)]:
      said = [(claim.text, claim.values) for claim in animals.claims(who, TODAY)]
      facts = animals.guide(who, animals.ANIMALS['wolf'])
      said += [(fact.text, fact.values) for fact in facts]
      texts |= {fact.name for fact in facts} | {fact.more for fact in facts if fact.more}
      for text, values in said:
        texts.add(text)
        for words in i18n.WORDS.values():
          i18n.filled(words.get(text, text), values)
    for words in i18n.WORDS.values():
      self.assertEqual(texts - words.keys(), set())


if __name__ == '__main__':
  unittest.main()
