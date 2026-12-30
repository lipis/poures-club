"""The good morning of the small ones of a family (main/family_morning.py)."""

from collections import namedtuple
from datetime import date, datetime, timedelta
import os
import sys
import unittest

import flask

MAIN = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'main')
sys.path.insert(0, MAIN)

import family_clock  # noqa: E402
import family_cohorts  # noqa: E402
import family_morning  # noqa: E402
import i18n  # noqa: E402

One = namedtuple('One', 'id nickname called username birthday call_url', defaults=('',))

GRAN = One(1, 'Gran', 'Gran', 'gran', date(1955, 6, 3))
UNCLE = One(2, 'Uncle', 'Uncle', 'uncle', date(1980, 9, 9), 'https://wa.me/301')
AUNT = One(3, 'Aunt', 'Aunt', 'aunt', date(1984, 1, 20), 'https://wa.me/302')
KID = One(4, 'Kid', 'Kiddo', 'kid', date(2019, 5, 2))
TEEN = One(5, 'Teen', 'Teen', 'teen', date(2014, 2, 11))
NOBODY = One(6, 'New', 'New', 'new', None)  # nobody has said when they were born

HOME = ('family', {}, '')
DAY = timedelta(days=1)


def house(day, **news):
  """The house on that morning, with nothing new in it."""
  people = [GRAN, UNCLE, AUNT, KID, TEEN, NOBODY]
  at = family_morning.on(day)
  lives = {one.id: family_clock.Life(one.birthday, None, at) for one in people if one.birthday}
  known = {'ready': set(), 'has_film': True, 'came': [], 'drawn': [], 'photos': 0, 'left': {}}
  known['uncles'] = {KID.id: [UNCLE, AUNT], TEEN.id: []}
  return family_morning.House(people=people, lives=lives, **{**known, **news})


def morning(day, *kids, **news):
  return family_morning.morning(kids or [KID], house(day, **news), day)


def lines(day, *kids, **news):
  return morning(day, *kids, **news).body.split('\n')


class FamilyMorningTest(unittest.TestCase):
  def test_it_is_ten_in_greece_all_year(self):
    self.assertEqual(family_morning.on(date(2026, 12, 31)), datetime(2026, 12, 31, 8))
    self.assertEqual(family_morning.on(date(2027, 7, 1)), datetime(2027, 7, 1, 7))
    # The next one is today's, until it has rung.
    eve = date(2026, 12, 31)
    self.assertEqual(family_morning.next_day(datetime(2026, 12, 30, 22)), eve)
    self.assertEqual(family_morning.next_day(datetime(2026, 12, 31, 7, 59)), eve)
    self.assertEqual(family_morning.next_day(datetime(2026, 12, 31, 8)), eve + DAY)

  def test_every_day_has_something(self):
    """And never more than fits on the front of a phone, in all the languages."""
    app, before = flask.Flask('family_morning_test'), None
    with app.test_request_context():
      for number in range(366):
        day = date(2026, 12, 30) + number * DAY
        kids = ([KID], [TEEN], [KID, TEEN])[number % 3]
        then = house(day, left={KID.id: number % 10, TEEN.id: 1})
        lang = i18n.LANGUAGES[number % len(i18n.LANGUAGES)]
        with i18n.speaking(lang):
          title, body, (endpoint, _values, _part) = family_morning.morning(kids, then, day)
        self.assertRegex(title, r'^\S+ .*(Kiddo|Teen)', day)
        self.assertLessEqual(body.count('\n') + 1, family_morning.MOST, day)
        self.assertTrue(15 < len(body) < 240, (day, lang, body))
        self.assertTrue(endpoint.startswith('family'), day)
        for line in body.split('\n'):
          self.assertRegex(line, r'^\S+ \S', day)
          self.assertNotRegex(line, r'[{}]|None', day)
        # Another one than yesterday's.
        said = family_morning.morning([KID], then, day).body
        self.assertNotEqual(said, before, day)
        before = said

  def test_a_birthday(self):
    born = date(2027, 5, 2)
    title, body, to = morning(born)
    self.assertEqual(title, '🎂 Χρόνια πολλά, Kiddo!')
    # It is a Sunday, so there is their box too.
    self.assertEqual(body.split('\n')[0], '🎉 Σήμερα γίνεσαι 8!')
    self.assertEqual(lines(born)[1].split('!')[0], '💡 Το κουτί των ιδεών άνοιξε')
    self.assertEqual(to, ('family_life', {'username': 'kid'}, ''))
    self.assertEqual(lines(born - DAY)[0], '🎂 Αύριο: τα γενέθλιά σου!')
    self.assertEqual(lines(born - 3 * DAY)[0], '🎂 Σε 3 μέρες: τα γενέθλιά σου!')
    # On the phone of somebody else it says whose, and nobody hears of their own like that.
    self.assertTrue(morning(born, TEEN).title.endswith(' Καλημέρα, Teen!'))
    self.assertIn('Γενέθλια σήμερα: Kid.', lines(born, TEEN)[0])
    # Who is wished on the phone that rings for both.
    title, body, to = morning(born, TEEN, KID)
    self.assertEqual(title, '🎂 Χρόνια πολλά, Kiddo!')
    self.assertEqual(to, ('family_life', {'username': 'kid'}, ''))
    self.assertTrue(morning(born - DAY, TEEN, KID).title.startswith('☀️ Καλημέρα, Teen και Kiddo'))
    self.assertEqual(lines(born - DAY, TEEN, KID)[0], '🎂 Αύριο: Kid, 8 χρόνια')

  def test_what_they_come_to(self):
    school = date(2027, 9, 13)
    self.assertEqual(family_clock.next_bell(date(2027, 9, 1)), school)
    self.assertEqual(lines(school - 3 * DAY)[0], '🎒 Σε 3 μέρες: Γ΄ Δημοτικού!')
    self.assertEqual(lines(school)[0], '🎒 Σήμερα: Γ΄ Δημοτικού!')
    weeks = KID.birthday + 400 * 7 * DAY
    self.assertIn('🎯 Σήμερα: 400 εβδομάδες ζωής!', lines(weeks))
    self.assertIn('🎯 Σήμερα: Kid, 400 εβδομάδες', lines(weeks, TEEN))

  def test_the_new_year(self):
    said = lines(date(2026, 12, 30))
    self.assertEqual(said[0], '🤫 Το 2027 έρχεται σε 2 μέρες. Ώρα για την κρυφή κάρτα!')
    self.assertEqual(said[1], '🎅 Ο Άγιος Βασίλης έρχεται: 1.026.000 χιλιόμετρα ακόμα!')
    paper = ('family_draw', {'username': 'kid', 'card': 1}, '')
    self.assertEqual(morning(date(2026, 12, 30)).to, paper)
    # Once theirs is ready, and only then, they are told when it opens.
    eve, ready = date(2026, 12, 31), {'ready': {KID.id}}
    self.assertEqual(lines(eve)[0], '🤫 Απόψε αλλάζει ο χρόνος! Η κρυφή κάρτα περιμένει ακόμα.')
    said = lines(eve, **ready)
    self.assertEqual(said[0], '💌 Οι κρυφές κάρτες ανοίγουν απόψε στις 12, μπροστά σε όλους!')
    self.assertEqual(said[1], '🎅 Ο Άγιος Βασίλης μόλις πέρασε το φεγγάρι!')
    self.assertEqual(morning(eve, **ready).to, ('family', {}, 'eve'))
    # With two on one phone, for the one who hasn't made it.
    self.assertEqual(
      morning(eve, KID, TEEN, **ready).to, ('family_draw', {'username': 'teen', 'card': 1}, '')
    )
    title, body, to = morning(eve + DAY, **ready)
    self.assertEqual((title, to), ('🎆 Καλή χρονιά, Kiddo!', HOME))
    self.assertTrue(body.startswith('🎅 Ήρθε ο Άγιος Βασίλης!\n💌 Οι κρυφές κάρτες άνοιξαν'))
    self.assertNotIn('💌', morning(eve + DAY).body)
    self.assertNotRegex(morning(eve + 2 * DAY, **ready).body, '🎅|💌')
    self.assertEqual(morning(date(2027, 12, 25)).title, '🎄 Καλά Χριστούγεννα, Kiddo!')

  def test_what_has_changed_since_yesterday(self):
    day = date(2027, 3, 16)
    news = {'came': [AUNT], 'drawn': [TEEN, KID], 'photos': 1}
    title, body, to = morning(day, **news)
    self.assertEqual(
      body.split('\n'),
      [
        '🔔 Ντιν ντον! Μπήκε στο σπίτι: Aunt',
        '🖍️ Καινούρια ζωγραφιά: Teen',
        '📷 Μία καινούρια φωτογραφία!',
      ],
    )
    self.assertEqual(to, HOME)
    self.assertEqual(morning(day, drawn=[TEEN]).to, ('family', {}, 'fridge'))
    self.assertEqual(lines(day, photos=12)[0], '📷 12 καινούριες φωτογραφίες!')
    # What they did themselves isn't news to them.
    self.assertNotRegex(morning(day, came=[KID], drawn=[KID]).body, '🔔|🖍️')

  def test_a_day_with_no_news(self):
    """Something to do four days a week, and always something to know."""
    monday = date(2027, 3, 15)
    week = [lines(monday + number * DAY) for number in range(7)]
    self.assertEqual([len(said) for said in week], [1, 1, 2, 1, 2, 2, 2])
    self.assertEqual(week[2][0], '🖍️ Το ψυγείο θέλει μια καινούρια ζωγραφιά!')
    self.assertTrue(week[5][0].startswith('🍿'))
    # Somebody else every week, and nobody for whoever has no number to call.
    fridays = [lines(monday + 4 * DAY + weeks * 7 * DAY)[0] for weeks in range(2)]
    self.assertEqual({said.split(': ')[1] for said in fridays}, {'Uncle!', 'Aunt!'})
    self.assertEqual(len(lines(monday + 4 * DAY, uncles={KID.id: [GRAN]})), 1)
    self.assertEqual(len(lines(monday + 4 * DAY, TEEN)), 1)
    self.assertEqual(len(lines(monday + 5 * DAY, has_film=False)), 1)

  def test_what_is_left_of_their_patch(self):
    """Every other day without much news, and before all that is only to know."""
    monday, left = date(2027, 3, 15), {KID.id: 4, TEEN.id: 1}
    week = [morning(monday + number * DAY, left=left) for number in range(14)]
    said = [each for each in week if '🧵 Στο σήμα σου λείπουν 4 βελονιές!' in each.body.split('\n')]
    self.assertEqual(len(said), 7)
    tops = [each for each in said if each.body.startswith('🧵')]
    self.assertGreater(len(tops), 3)
    for each in tops:
      self.assertEqual(each.to, ('family', {}, 'mission'))
    day = next(monday + number * DAY for number in range(2) if '🧵' in week[number].body)
    first = lambda *kids, **news: lines(day, *kids, **news)[0]
    self.assertEqual(first(TEEN, left=left), '🧵 Μία βελονιά ακόμα, και το σήμα είναι δικό σου!')
    self.assertEqual(first(TEEN, KID, left=left), '🧵 Το σήμα θέλει ακόμα βελονιές: Teen και Kid')
    # Of two on the same phone only whoever isn't done, and nothing once both of them are.
    self.assertEqual(
      first(TEEN, KID, left={TEEN.id: 0, KID.id: 2}), '🧵 Το σήμα θέλει ακόμα βελονιές: Kid'
    )
    self.assertNotIn('🧵', first(TEEN, KID, left={TEEN.id: 0, KID.id: 0}))
    # News of the day come first, and then there is no room for it.
    self.assertNotIn('🧵', '\n'.join(lines(day, came=[AUNT], photos=2, left=left)))

  def test_a_sunday_leads_to_their_box(self):
    sunday = date(2027, 1, 3)
    title, body, to = morning(sunday)
    self.assertTrue(title.endswith(' Καλημέρα, Kiddo!'))
    asks = 'Τι να κάνουμε όλοι μαζί το 2027;'
    self.assertEqual(body.split('\n')[0], '💡 Το κουτί των ιδεών άνοιξε! ' + asks)
    self.assertEqual(to, ('family', {}, 'box'))
    # Another one every week, before all that isn't of the day itself.
    said = [lines(sunday + weeks * 7 * DAY, came=[AUNT], photos=2)[0] for weeks in range(1, 4)]
    self.assertEqual(len(set(said)), 3)
    self.assertTrue(all(line.startswith('💡') for line in said), said)
    # There is none on the other days, or with nobody to write to, unless it is for both.
    for number in range(1, 7):
      self.assertNotIn('💡', morning(sunday + number * DAY).body)
    self.assertNotIn('💡', morning(sunday, TEEN).body)
    self.assertIn('💡', morning(sunday, TEEN, KID).body)

  def test_the_generations_are_those_of_the_house(self):
    """Somebody to ask is there for each of them."""
    said = ' '.join(lines(date(2027, 3, 1) + number * DAY)[-1] for number in range(120))
    for cohort, members in family_cohorts.members(house(date(2027, 3, 1)).people):
      self.assertEqual(' %s: ' % cohort.name in said, bool(members), cohort.name)


if __name__ == '__main__':
  unittest.main()
