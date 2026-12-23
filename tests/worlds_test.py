from datetime import date
from datetime import datetime
from datetime import timedelta
import os
import re
import sys
import unittest
from unittest import mock

MAIN = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'main')
sys.path.insert(0, MAIN)

import clubs
import i18n
import panta_rhei
import worlds

# Made up, like everybody here.
BORN = date(1981, 4, 18)
NOW = datetime(2026, 12, 23, 22, 0)
LEAP = date(1980, 2, 29)
GREEK = re.compile('[\u0370-\u03ff\u1f00-\u1fff]')


def life(days, now=NOW):
  """Somebody who is that many days old."""
  return worlds.Life(panta_rhei.to_local(now).date() - timedelta(days=days), now)


def one(key, birthday=BORN, now=NOW):
  [world] = worlds.of(birthday, [key], now)
  return world


def words(birthday, now):
  """Every text the worlds of a life have on the page."""
  found = []
  for world in worlds.of(birthday, clubs.KEYS, now):
    today = world.today
    found += [world.name, today.number, today.what, today.note, today.line]
    found += [text for spot in today.distances for text in (spot.name, spot.done)]
    for mark in world.reached + world.passed + world.coming:
      found += [mark.title, mark.note]
  return found


class LifeTest(unittest.TestCase):
  def test_days_change_at_midnight_in_greece(self):
    at = panta_rhei.midnight(date(2026, 12, 24))
    self.assertEqual(worlds.Life(BORN, at - timedelta(seconds=1)).days, 16685)
    self.assertEqual(worlds.Life(BORN, at).days, 16686)
    self.assertEqual(worlds.Life(BORN, at).weeks, 2383)

  def test_years_change_on_the_birthday(self):
    def years(birthday, day):
      return worlds.Life(birthday, panta_rhei.midnight(day)).years

    self.assertEqual(years(BORN, date(2026, 4, 17)), 44)
    self.assertEqual(years(BORN, date(2026, 4, 18)), 45)
    self.assertEqual(years(LEAP, date(2027, 2, 28)), 46)
    self.assertEqual(years(LEAP, date(2027, 3, 1)), 47)
    self.assertEqual(years(LEAP, date(2028, 2, 29)), 48)

  def test_when_a_life_comes_to_a_number(self):
    def day(number, unit, days=0):
      at = worlds.Life(BORN, NOW).at(worlds.When(number, unit, days))
      return panta_rhei.to_local(at).date()

    self.assertEqual(day(16666, 'days'), date(2026, 12, 4))
    self.assertEqual(day(2500, 'weeks'), date(2029, 3, 17))
    self.assertEqual(day(40, 'years', 40), date(2021, 5, 28))
    self.assertEqual(day(384400, worlds.KM), date(2025, 2, 23))
    self.assertEqual(day(384400, 'hours'), date(2025, 2, 23))

  def test_a_life_has_begun_before_it_is_noon(self):
    morning = datetime(2026, 12, 23, 6)
    today = worlds.Life(date(2026, 12, 23), morning)
    self.assertEqual((today.days, today.weeks, today.years, today.whole('hours')), (0, 0, 0, 0))


class WorldsTest(unittest.TestCase):
  def setUp(self):
    self.speak('el')

  def speak(self, lang):
    patcher = mock.patch.object(i18n, 'get_lang', return_value=lang)
    patcher.start()
    self.addCleanup(patcher.stop)

  def test_every_club_has_a_world_and_a_look(self):
    self.assertEqual(set(worlds.WORLDS), set(clubs.KEYS))
    with open(os.path.join(MAIN, 'static/src/style/panta-rhei.css'), encoding='utf-8') as source:
      looks = set(re.findall(r"\[data-world='([\w-]+)'\]", source.read()))
    self.assertEqual(looks, set(clubs.KEYS))
    # In the order of the clubs, whatever the order on the profile.
    keys = [world.key for world in worlds.of(BORN, list(reversed(clubs.KEYS)), NOW)]
    self.assertEqual(keys, [key for key in clubs.KEYS if key in worlds.WORLDS])
    self.assertEqual(worlds.of(BORN, [], NOW), [])
    self.assertEqual(worlds.of(BORN, ['a-club-that-closed'], NOW), [])

  def test_marks_are_in_order_each_on_its_own_moment(self):
    for birthday in (BORN, LEAP, date(1999, 1, 5)):
      for key in clubs.KEYS:
        timed = worlds._timed(worlds.Life(birthday, NOW), key)
        moments = [at for at, _when, _note in timed]
        self.assertEqual(moments, sorted(moments))
        whens = [when for _at, when, _note in timed]
        self.assertEqual(len(set(whens)), len(whens), key)
        world = one(key, birthday)
        self.assertTrue(world.coming, key)
        self.assertLessEqual(max(len(world.coming), len(world.passed)), worlds.SHOWN)
        self.assertTrue(all(mark.left > 0 for mark in world.coming))
        self.assertTrue(all(mark.left == 0 for mark in world.reached))
        self.assertTrue(all(mark.left < 0 for mark in world.passed))
        self.assertTrue(0 <= world.share <= 1)

  def test_any_age_has_its_worlds(self):
    for years in range(111):
      for world in worlds.of(date(2026 - years, 3, 3), clubs.KEYS, NOW):
        self.assertTrue(world.today.number and world.today.line and world.today.note, world.key)
        self.assertTrue(world.coming or world.passed)
    # Born this very morning, and a birthday that is still to come.
    for birthday in (date(2026, 12, 24), date(2027, 5, 1)):
      self.assertEqual(len(worlds.of(birthday, clubs.KEYS, NOW)), len(clubs.KEYS))

  def test_a_mark_is_today_for_the_whole_day(self):
    day = date(2026, 12, 4)
    midnight = panta_rhei.midnight(day)

    def world(hours):
      return one('poker', now=midnight + timedelta(hours=hours))

    # The clock gets there at noon, but the whole day is the number's.
    for hours in (0, 11, 13, 23.9):
      now = world(hours)
      self.assertEqual(now.reached, [worlds.Mark(day, 0, '16.666 μέρες', 'Καρέ εξάρια')])
      self.assertEqual(now.coming[0][2:], ('17.111 μέρες', 'Καρέ άσοι'))
      # The way to the next one starts over.
      self.assertLess(now.share, 0.01)
    before, after = world(-0.1), world(24)
    self.assertEqual((before.reached, after.reached), ([], []))
    self.assertEqual(before.coming[0], worlds.Mark(day, 1, '16.666 μέρες', 'Καρέ εξάρια'))
    self.assertEqual(after.passed[0], worlds.Mark(day, -1, '16.666 μέρες', 'Καρέ εξάρια'))
    self.assertGreater(before.share, 0.99)

  def test_every_text_has_its_english(self):
    ages = [date(year, month, 3) for year in range(1930, 2027, 4) for month in (1, 6, 9)]
    greek = {text for birthday in ages for text in words(birthday, NOW)}
    self.assertTrue(any('Καρέ' in text for text in greek))
    self.speak('en')
    self.assertEqual(
      {t for birthday in ages for t in words(birthday, NOW) if GREEK.search(t)}, set()
    )
    # And every mark there is, not only the ones on somebody's page today.
    for marks, _today in worlds.WORLDS.values():
      for when, note in marks:
        text = note() if callable(note) else i18n.gettext(note)
        self.assertIsNone(GREEK.search(text + worlds._title(when)), text)


class ClubsTest(unittest.TestCase):
  """What each club makes of a life."""

  def setUp(self):
    patcher = mock.patch.object(i18n, 'get_lang', return_value='el')
    patcher.start()
    self.addCleanup(patcher.stop)

  def test_tennis_counts_weeks_as_points(self):
    world = one('tennis')
    self.assertEqual(world.today.line, '2.383 βαθμοί')
    self.assertEqual(
      [(mark.day, mark.title, mark.note) for mark in world.coming],
      [
        (date(2029, 3, 17), '2.500 εβδομάδες', 'Ένα Grand Slam και ένα ATP 500'),
        (date(2038, 10, 16), '3.000 εβδομάδες', 'Ένα Grand Slam και ένα Masters 1000'),
        (date(2041, 4, 18), '60 χρόνια', '6-0, bagel'),
      ],
    )
    self.assertEqual(world.passed[1].title, '40 χρόνια και 40 μέρες')
    self.assertEqual(world.passed[1].note, '40-40, deuce')
    self.assertEqual(worlds.tennis_today(life(7)).line, '1 βαθμός')

  def test_poker_hands(self):
    for days, hand in (
      (16685, 'Ζευγάρι εξάρια'),
      (16686, 'Τρία εξάρια'),
      (16666, 'Καρέ εξάρια'),
      (11111, 'Πέντε άσοι'),
      (10000, 'Καρέ δεκάρια'),
      (10101, 'Φουλ, άσοι και δεκάρια'),
      (10010, 'Φουλ, δεκάρια και άσοι'),
      (13131, 'Φουλ, άσοι και τριάρια'),
      (11312, 'Τρεις άσοι'),
      (15665, 'Δύο ζευγάρια, εξάρια και πεντάρια'),
      (12321, 'Δύο ζευγάρια, άσοι και δυάρια'),
      (12345, 'Κέντα'),
      (15342, 'Κέντα'),
      (20345, 'Ψηλό φύλλο, δεκάρι'),  # the ten doesn't go with a two
      (16790, 'Ψηλό φύλλο, άσος'),
      (27896, 'Ψηλό φύλλο, εννιάρι'),
      (9999, 'Καρέ εννιάρια'),
      (1234, 'Ψηλό φύλλο, άσος'),  # four cards make no straight
      (7, 'Ψηλό φύλλο, εφτάρι'),
      (0, 'Ψηλό φύλλο, δεκάρι'),
    ):
      self.assertEqual(worlds.hand(days), hand, days)
      self.assertTrue(worlds.poker_today(life(days)).what, days)

  def test_the_better_hand(self):
    better = [
      11111,  # five of a kind
      17111,  # four aces
      16666,  # four sixes
      10101,  # a full house, aces first
      10010,
      23456,  # straights, the higher first
      12345,
      12131,  # three aces
      16686,
      16619,  # two pairs, aces and sixes
      16633,
      11234,  # a pair of aces
      16685,
      17890,  # high cards: ace, ten
      17869,
      25849,
    ]
    strengths = [worlds.strength(days) for days in better]
    self.assertEqual(strengths, sorted(strengths, reverse=True))
    self.assertEqual(len({str(strength) for strength in strengths}), len(better))
    # The order of the cards makes no difference.
    self.assertEqual(worlds.strength(16685), worlds.strength(18566))

  def test_no_card_comes_twice(self):
    for days in range(0, 40000):
      dealt = worlds.cards(days)
      self.assertEqual(len(dealt), len(str(days)))
      if days % 11111 or not days:
        self.assertEqual(len(set(dealt)), len(dealt), days)
        self.assertTrue(len(dealt) < 5 or len({card.suit for card in dealt}) > 1, days)
    self.assertEqual(
      [card.rank + card.suit[0] for card in worlds.cards(16085)], ['As', '6h', '10d', '8c', '5s']
    )

  def test_poker_waits_for_four_of_a_kind(self):
    marks = {when.number: note for when, note in worlds.WORLDS['poker'][0]}
    for days in (6666, 10000, 14444, 16666, 17111, 20000, 21222, 29999):
      self.assertIn(days, marks)
    for days, note in marks.items():
      kind, _digits = worlds._read(days)
      self.assertEqual(
        kind,
        worlds.FIVE if days % 11111 == 0 else worlds.STRAIGHT if note == 'Κέντα' else worlds.FOUR,
      )
    # Four in a row to look at, and not another one of them next to five.
    for days in (11110, 11112, 16616, 16685):
      self.assertNotIn(days, marks)

  def test_the_best_hand_of_the_day(self):
    today = panta_rhei.to_local(NOW).date()

    def born(days):
      return today - timedelta(days=days)

    pair, fours, sames = born(16685), born(16666), born(18566)
    self.assertEqual(worlds.best_hands([('a', pair), ('b', fours)], NOW), ['b'])
    self.assertEqual(worlds.best_hands([('a', pair), ('c', sames)], NOW), ['a', 'c'])
    self.assertEqual(worlds.best_hands([('b', fours)], NOW), [])
    self.assertEqual(worlds.best_hands([], NOW), [])

  def test_chess_titles_at_their_rating(self):
    def title(weeks):
      today = worlds.chess_today(life(weeks * 7))
      return today.number, today.what, today.line

    self.assertEqual(title(1199), ('1.199', 'Elo', 'Elo 1.199'))
    self.assertEqual(title(1200), ('1.200', 'Class D', 'Class D'))
    self.assertEqual(title(2399)[1], 'FIDE Master')
    self.assertEqual(title(2400)[1], 'International Master')
    self.assertEqual(title(2500)[1], 'Grandmaster')
    self.assertEqual(title(3600)[1], 'Super grandmaster')

  def test_agents_wait_for_powers_of_two(self):
    marks = {(when.unit, when.number): note for when, note in worlds.WORLDS['agents'][0]}
    self.assertTrue(all(number & (number - 1) == 0 for _unit, number in marks))
    self.assertEqual(marks['days', 16384](), '2¹⁴ = 16K')
    self.assertEqual(marks['weeks', 4096](), '2¹² = 4K')
    self.assertEqual(marks['years', 64](), '2⁶')
    self.assertEqual(marks['seconds', 2**30](), '2³⁰ = 1G')
    self.assertEqual(marks['seconds', 2**31], '2³¹, εδώ ξεχειλίζουν τα 32 bit')
    self.assertNotIn(('years', 128), marks)
    today = worlds.agents_today(life(16384))
    self.assertEqual((today.number, today.line), ('0b100000000000000',) * 2)

  def test_the_garmin_clubs_count_kilometres(self):
    world = one('cycling')
    # One for every hour on the clock, which runs with it.
    self.assertEqual((world.today.number, world.today.live), ('400.453', '00'))
    self.assertEqual(
      [(spot.name, spot.done) for spot in world.today.distances],
      [
        ('Όλη η Αφρική, Κάιρο ως Κέιπ Τάουν', '36,4×'),
        ('Ο γύρος της Γης', '9,9×'),  # 9.993: the tenth isn't done yet
        ('Ως το Φεγγάρι', '1,0×'),
        ('Ως τον Ήλιο', '0,26%'),
      ],
    )
    self.assertEqual(world.coming[0].note, '10 γύροι της Γης')
    self.assertEqual(world.coming[0].title, '400.750 χλμ.')
    self.assertEqual(world.passed[0].note, 'Ως το Φεγγάρι')
    self.assertEqual(one('marathon').today.line, '9.490 μαραθώνιοι')
    done = [spot.done for spot in worlds._distances(384399)]
    self.assertEqual(done[2], '99%')
    runs = [when.number for when, _note in worlds._marathon_marks()]
    self.assertIn(round(10000 * 42.195), runs)

  def test_warcraft_levels(self):
    def hero(weeks):
      today = worlds.warcraft_today(life(weeks * 7))
      return today.number, today.what

    self.assertEqual(hero(199), ('Level 1', '199 / 200 XP'))
    self.assertEqual(hero(200), ('Level 2', '200 / 500 XP'))
    self.assertEqual(hero(1999), ('Level 5', '1.999 / 2.000 XP'))
    self.assertEqual(hero(2000), ('Level 6', '2.000 / 2.700 XP'))
    self.assertEqual(hero(5400), ('Level 10', '5.400 XP'))
    for years, upkeep in ((50, '50/100, No'), (51, '51/100, Low'), (81, '81/100, High')):
      note = worlds.warcraft_today(worlds.Life(date(2026 - years, 5, 1), NOW)).note
      self.assertIn('%s Upkeep' % upkeep, note)

  def test_courts_points_and_games(self):
    self.assertEqual(one('padel').today.line, '11 γήπεδα')
    self.assertEqual(worlds.padel_today(life(200 * 7)).line, '1 γήπεδο')
    self.assertEqual(worlds.padel_today(life(200 * 7 - 1)).line, '0 γήπεδα')
    self.assertEqual(one('beach-volley').today.line, '45 πόντοι')
    notes = {when.number: note for when, note in worlds.WORLDS['beach-volley'][0]}
    self.assertEqual((notes[7], notes[21]), ('Αλλαγή πλευράς', 'Το πρώτο σετ'))
    self.assertEqual(one('3on3').today.line, '2.402.718 παιχνίδια')
    self.assertIn('333 εναντίον 333', [mark.note for mark in one('3on3').passed])


class DueTest(unittest.TestCase):
  def setUp(self):
    patcher = mock.patch.object(i18n, 'get_lang', return_value='el')
    patcher.start()
    self.addCleanup(patcher.stop)

  def told(self, keys, day, birthday=BORN):
    return [(key, mark.title, mark.note) for key, _name, mark in worlds.due(birthday, keys, day)]

  def test_on_the_day_and_to_the_clubs_that_count_it(self):
    day = date(2026, 12, 4)
    hand = ('poker', '16.666 μέρες', 'Καρέ εξάρια')
    self.assertEqual(self.told(clubs.KEYS, day), [hand])
    self.assertEqual(self.told(['tennis', 'chess'], day), [])
    self.assertEqual(self.told([], day), [])
    for other in (date(2026, 12, 3), date(2026, 12, 5)):
      self.assertEqual(self.told(clubs.KEYS, other), [])

  def test_a_lap_of_the_world_is_told_once(self):
    day = date(2027, 1, 5)
    lap = ('400.750 χλμ.', '10 γύροι της Γης')
    self.assertEqual(self.told(['marathon', 'cycling'], day), [('marathon', *lap)])
    self.assertEqual(self.told(['cycling'], day), [('cycling', *lap)])
    # Two clubs that see something else in the same weeks both tell it.
    self.assertEqual(
      self.told(clubs.KEYS, date(2029, 3, 17)),
      [
        ('tennis', '2.500 εβδομάδες', 'Ένα Grand Slam και ένα ATP 500'),
        ('chess', '2.500 εβδομάδες', 'Grandmaster'),
      ],
    )

  def test_every_mark_is_told_on_the_day_the_page_says(self):
    for birthday in (BORN, LEAP):
      for key in clubs.KEYS:
        for mark in one(key, birthday).coming:
          self.assertIn((key, mark.title, mark.note), self.told([key], mark.day, birthday))

  def test_a_few_a_year_not_more(self):
    for birthday in (BORN, LEAP, date(1999, 1, 5)):
      for key in clubs.KEYS:
        timed = worlds._timed(worlds.Life(birthday, NOW), key)
        grown = [at.year for at, _when, _note in timed if at.year >= birthday.year + 18]
        self.assertLessEqual(max(map(grown.count, grown)), 3, key)

  def test_a_page_opens_on_the_club_whose_number_comes_next(self):
    self.assertEqual(worlds.front(BORN, clubs.KEYS, NOW).key, 'marathon')
    self.assertEqual(worlds.front(BORN, ['tennis', 'chess', 'padel'], NOW).key, 'chess')
    self.assertEqual(worlds.front(BORN, ['tennis', 'poker'], NOW).key, 'poker')
    self.assertEqual(worlds.front(BORN, ['tennis', 'poker'], datetime(2028, 3, 1)).key, 'tennis')
    self.assertIsNone(worlds.front(BORN, [], NOW))
    self.assertEqual(worlds.front(BORN, ['tennis'], NOW), one('tennis'))


if __name__ == '__main__':
  unittest.main()
