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

# Made up, like everybody here. Noon is where a life without an hour begins:
# in the summer that is, so its days change at 11:00 all winter.
BORN = datetime(1981, 4, 18, 12)
LEAP = datetime(1980, 2, 29, 12)
NOW = datetime(2026, 12, 23, 22, 0)  # midnight in Greece
GREEK = re.compile('[\u0370-\u03ff\u1f00-\u1fff]')


def life(days, now=NOW):
  """Somebody who has just become that many days old."""
  return worlds.Life(born(days, now), now)


def born(days, now=NOW):
  return panta_rhei.to_local(now).replace(tzinfo=None) - timedelta(days=days)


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
  def test_days_change_with_the_clock_and_not_at_midnight(self):
    at = panta_rhei.to_utc(datetime(2026, 12, 24, 11))
    self.assertEqual(worlds.Life(BORN, at - timedelta(seconds=1)).days, 16685)
    self.assertEqual(worlds.Life(BORN, at).days, 16686)
    self.assertEqual(worlds.Life(BORN, at).weeks, 2383)
    # And that much later for who was born that much later.
    later = timedelta(hours=2, minutes=35)
    self.assertEqual(worlds.Life(BORN + later, at).days, 16685)
    self.assertEqual(worlds.Life(BORN + later, at + later).days, 16686)

  def test_years_change_on_the_birthday(self):
    def years(birthday, *now):
      return worlds.Life(birthday, panta_rhei.to_utc(datetime(*now))).years

    self.assertEqual(years(BORN, 2026, 4, 18, 11, 59), 44)
    self.assertEqual(years(BORN, 2026, 4, 18, 12), 45)
    self.assertEqual(years(LEAP, 2027, 2, 28, 23), 46)
    self.assertEqual(years(LEAP, 2027, 3, 1, 12), 47)
    self.assertEqual(years(LEAP, 2028, 2, 29, 12), 48)

  def test_when_a_life_comes_to_a_number(self):
    def at(number, unit, days=0, birthday=BORN):
      moment = worlds.Life(birthday, NOW).at(worlds.When(number, unit, days))
      return panta_rhei.to_local(moment).replace(tzinfo=None)

    self.assertEqual(at(16666, 'days'), datetime(2026, 12, 4, 11))
    self.assertEqual(at(2500, 'weeks'), datetime(2029, 3, 17, 11))
    self.assertEqual(at(40, 'years', 40), datetime(2021, 5, 28, 12))
    self.assertEqual(at(384400, worlds.KM), datetime(2025, 2, 23, 3))
    self.assertEqual(at(384400, 'hours'), datetime(2025, 2, 23, 3))
    # To the second, and all of it by the hour they were born.
    self.assertEqual(at(2**30, 'seconds'), datetime(2015, 4, 28, 1, 37, 4))
    late = BORN.replace(hour=23, minute=5)
    self.assertEqual(at(2**30, 'seconds', birthday=late), datetime(2015, 4, 28, 12, 42, 4))
    self.assertEqual(at(384400, worlds.KM, birthday=late), datetime(2025, 2, 23, 14, 5))
    self.assertEqual(at(40, 'years', birthday=late), datetime(2021, 4, 18, 23, 5))

  def test_a_life_has_begun_before_its_hour(self):
    morning = datetime(2026, 12, 23, 6)
    today = worlds.Life(datetime(2026, 12, 23, 12), morning)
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
    for birthday in (BORN, LEAP, datetime(1999, 1, 5, 23, 59)):
      for key in clubs.KEYS:
        timed = worlds._timed(worlds.Life(birthday, NOW), key)
        moments = [at for at, _when, _note in timed]
        self.assertEqual(moments, sorted(moments))
        whens = [when for _at, when, _note in timed]
        self.assertEqual(len(set(whens)), len(whens), key)
        world = one(key, birthday)
        self.assertTrue(world.coming, key)
        self.assertLessEqual(max(len(world.coming), len(world.passed)), worlds.SHOWN)
        marks = world.reached + world.coming + world.passed
        self.assertTrue(all(mark.left == mark.at - NOW for mark in marks))
        self.assertTrue(all(mark.left > timedelta() for mark in world.coming))
        self.assertTrue(all(mark.left < timedelta() for mark in world.passed))
        self.assertTrue(0 <= world.share <= 1)

  def test_any_age_has_its_worlds(self):
    for years in range(111):
      for world in worlds.of(datetime(2026 - years, 3, 3, 12), clubs.KEYS, NOW):
        self.assertTrue(world.today.number and world.today.line and world.today.note, world.key)
        self.assertTrue(world.coming or world.passed)
    # Born this very morning, and a birthday that is still to come.
    for birthday in (datetime(2026, 12, 24, 12), datetime(2027, 5, 1, 12)):
      self.assertEqual(len(worlds.of(birthday, clubs.KEYS, NOW)), len(clubs.KEYS))

  def test_a_mark_is_today_for_the_whole_day(self):
    midnight = panta_rhei.midnight(date(2026, 12, 4))
    at = midnight + timedelta(hours=11)

    def world(hours):
      return one('poker', now=midnight + timedelta(hours=hours))

    def mark(hours):
      return worlds.Mark(at, timedelta(hours=hours), '16.666 μέρες', 'Καρέ εξάρια')

    # The clock gets there at 11:00, but the whole day is the number's.
    for hours in (0, 10, 11, 23):
      now = world(hours)
      self.assertEqual(now.reached, [mark(11 - hours)])
      self.assertEqual(now.today.what == 'Καρέ εξάρια', hours >= 11)
      self.assertEqual(now.coming[0][2:], ('17.111 μέρες', 'Καρέ άσοι'))
      # The way to the next one starts over.
      self.assertLess(now.share, 0.01)
    before, after = world(-1), world(24)
    self.assertEqual((before.reached, after.reached), ([], []))
    self.assertEqual(before.coming[0], mark(12))
    self.assertEqual(after.passed[0], mark(-13))
    self.assertGreater(before.share, 0.99)

  def test_every_text_has_its_english(self):
    ages = [datetime(year, month, 3, 12) for year in range(1930, 2027, 4) for month in (1, 6, 9)]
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
      [(panta_rhei.moment(mark.at), mark.title, mark.note) for mark in world.coming],
      [
        ('17 Μαρτίου 2029, 11:00', '2.500 εβδομάδες', 'Ένα Grand Slam και ένα ATP 500'),
        ('16 Οκτωβρίου 2038, 12:00', '3.000 εβδομάδες', 'Ένα Grand Slam και ένα Masters 1000'),
        ('18 Απριλίου 2041, 12:00', '60 χρόνια', '6-0, bagel'),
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

  def test_the_next_hand_comes_at_its_hour(self):
    note = 'Κάθε ψηφίο ένα φύλλο: 16.685 μέρες ζωής. Επόμενο χέρι στις %s: τρία εξάρια.'
    self.assertEqual(one('poker').today.note, note % '11:00')
    self.assertEqual(one('poker', BORN + timedelta(minutes=95)).today.note, note % '12:35')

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

  def test_on_trails_a_life_goes_up_a_metre_a_week(self):
    world = one('trails')
    self.assertEqual((world.today.number, world.today.what), ('2.383', 'μέτρα'))
    self.assertEqual(world.today.line, '2.383 μέτρα')
    self.assertEqual(
      [(spot.name, spot.done) for spot in world.today.distances],
      [('Ο Όλυμπος', '81%'), ('Το Mont Blanc', '49%'), ('Το Έβερεστ', '26%')],
    )
    # The mountains of a life, each one when it gets as high.
    self.assertEqual(world.passed[0].note, 'Άθως')
    self.assertEqual(
      [(mark.title, mark.note) for mark in world.coming[:2]],
      [('2.407 εβδομάδες', 'Ταΰγετος'), ('2.456 εβδομάδες', 'Ψηλορείτης')],
    )
    self.assertEqual([metres for metres, _name in worlds.PEAKS], sorted(dict(worlds.PEAKS)))
    self.assertEqual(worlds.trails_today(life(7)).line, '1 μέτρο')
    self.assertEqual(worlds.trails_today(life(2918 * 7)).distances[0].done, '1,0×')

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
      note = worlds.warcraft_today(worlds.Life(datetime(2026 - years, 5, 1, 12), NOW)).note
      self.assertIn('%s Upkeep' % upkeep, note)

  def test_dog_years(self):
    def years(*day, hour=12):
      world = one('bulldogs', now=panta_rhei.to_utc(datetime(*day, hour)))
      return world.today.number, world.today.what

    # Seven for each of ours, so the seventh one comes with the cake.
    self.assertEqual(years(2026, 4, 18), ('315', 'σκυλίσια χρόνια'))
    self.assertEqual(years(2026, 4, 18, hour=11), ('314', 'σκυλίσια χρόνια'))
    self.assertEqual(years(2026, 6, 9), ('316', 'σκυλίσια χρόνια'))
    self.assertEqual(years(2026, 6, 8), ('315', 'σκυλίσια χρόνια'))
    today = one('bulldogs').today
    self.assertEqual((today.number, today.line), ('319', '319 σκυλίσια χρόνια'))
    self.assertIn('γενέθλια κάθε 52 μέρες. Τα επόμενα σε 11 μέρες.', today.note)  # 4 January
    that_morning = panta_rhei.to_utc(datetime(2027, 1, 4, 9))
    self.assertIn('Τα επόμενα είναι σήμερα.', one('bulldogs', now=that_morning).today.note)
    # A puppy of two months is one already.
    self.assertEqual(worlds.bulldogs_today(life(60)).what, 'σκυλίσιος χρόνος')
    passed = [mark.title for mark in one('bulldogs').passed]
    self.assertIn('300 σκυλίσια χρόνια', [*passed, *(mark.note for mark in one('bulldogs').passed)])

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
    # Born right after a midnight in the summer time, it comes before one.
    early = BORN.replace(hour=0, minute=30)
    self.assertEqual(self.told(['poker'], date(2026, 12, 3), early), [hand])
    self.assertEqual(self.told(['poker'], day, early), [])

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
    for birthday in (BORN, LEAP, BORN.replace(hour=0, minute=30), LEAP.replace(hour=23)):
      for key in clubs.KEYS:
        for mark in one(key, birthday).coming:
          day = panta_rhei.to_local(mark.at).date()
          self.assertIn((key, mark.title, mark.note), self.told([key], day, birthday))

  def test_a_few_a_year_not_more(self):
    for birthday in (BORN, LEAP, datetime(1999, 1, 5, 12)):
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
