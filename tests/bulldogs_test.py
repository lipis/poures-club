"""The evenings of the Bulldogs (bulldogs.py): how one is called, who may do what and until
when, and what their page makes of them. The pages are in app_test.py."""

from datetime import date
from datetime import datetime
from datetime import time
from datetime import timedelta
import os
import sys
import unittest
from unittest import mock

# config reads this once, when it is first imported: see tests/app_test.py.
os.environ['POURES_TESTING'] = '1'
MAIN = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'main')
sys.path.insert(0, MAIN)

import bulldogs  # noqa: E402
import i18n  # noqa: E402
import model  # noqa: E402
import panta_rhei  # noqa: E402
import worlds  # noqa: E402

THURSDAY = date(2027, 1, 7)
FRIDAY = THURSDAY + timedelta(days=1)


def at(day, hour, minute=0):
  """That hour in Greece, as it is saved. 26 is two in the morning after."""
  return bulldogs.to_utc(datetime.combine(day, time()) + timedelta(hours=hour, minutes=minute))


NOW = at(THURSDAY, 18)


def user(number, name='', **more):
  name = name or 'Rex %d' % number
  more = {'clubs': [bulldogs.CLUB], 'active': True, **more}
  return model.User(id=number, name=name, nickname=name, username='rex%d' % number, **more)


REX, FIDO, LAIKA = user(1, 'Rex'), user(2, 'Fido'), user(3, 'Laika')
OWNER = user(4, 'Top', owns=[bulldogs.CLUB])
ADMIN = user(5, 'Root', admin=True, clubs=['tennis'])
CAT = user(6, 'Cat', clubs=['tennis'])


class Paper(bulldogs.Book):
  """The book without a datastore: a page is what was put on it, not what somebody holds."""

  def __init__(self, *evening_dbs):
    self.pages = {}
    for evening_db in evening_dbs:
      self.put(evening_db)

  def get(self, day, door=''):
    page = self.pages.get(bulldogs.page_of(day, door))
    return model.Evening(key=bulldogs.key_of(day, door), **page) if page else None

  def put(self, evening_db):
    self.pages[evening_db.key.id()] = evening_db.to_dict(exclude=['modified'])

  def drop(self, evening_db):
    del self.pages[evening_db.key.id()]

  def all(self):
    return [self.get(*bulldogs.read_page(page)) for page in self.pages]

  def write(self, fn):
    return fn()


def evening(day, *who, hour=21, minute=0, created=None, door='', **more):
  """One that the first of them has called, the day before if nobody says when."""
  start = at(day, hour, minute)
  return model.Evening(
    key=bulldogs.key_of(day, door),
    user_key=who[0].key,
    starts_at=start,
    going_keys=[user_db.key for user_db in who],
    created=created or start - timedelta(days=1),
    **more,
  )


class NightTest(unittest.TestCase):
  def test_the_night_belongs_to_the_day_before(self):
    for hour, day in ((18, THURSDAY), (24, THURSDAY), (28.9, THURSDAY), (29.1, FRIDAY)):
      self.assertEqual(bulldogs.tonight(at(THURSDAY, hour)), day, hour)

  def test_an_evening_is_coming_until_its_night_is_over(self):
    evening_db = evening(THURSDAY, REX)
    for hour, coming, started in (
      (18, True, False),
      (21, True, True),
      (28.9, True, True),
      (29.1, False, True),
    ):
      now = at(THURSDAY, hour)
      self.assertEqual(bulldogs.is_coming(evening_db, now), coming, hour)
      self.assertEqual(bulldogs.has_started(evening_db, now), started, hour)

  def test_the_hour_it_starts_when_nobody_says(self):
    usual = bulldogs.usual
    self.assertEqual(usual([], THURSDAY), bulldogs.OPENS)
    week = timedelta(days=7)
    book = [
      evening(THURSDAY - week, REX, hour=20, minute=30),
      evening(FRIDAY - week, REX, hour=22),
      evening(FRIDAY - 2 * week, REX, hour=21),
      evening(date(2026, 12, 21), REX, hour=22),
    ]
    # That of the last one on the same day, or else what most of the last ones had.
    self.assertEqual(usual(book, THURSDAY), time(20, 30))
    self.assertEqual(usual(book, FRIDAY), time(22))
    self.assertEqual(usual(book, date(2027, 1, 9)), time(22))

  def test_when_somebody_is_there_already(self):
    start = lambda day, now: bulldogs.to_local(bulldogs.start_of(day, bulldogs.OPENS, now))
    said = lambda *args: start(*args).strftime('%d %H:%M')
    self.assertEqual(said(THURSDAY, NOW), '07 21:00')
    self.assertEqual(said(THURSDAY, at(THURSDAY, 22, 50)), '07 22:30')
    # In the small hours it's still on that day.
    self.assertEqual(said(THURSDAY, at(THURSDAY, 25, 10)), '07 23:30')
    self.assertEqual(said(FRIDAY, at(THURSDAY, 22, 50)), '08 21:00')

  def test_nine_is_nine_in_summer_too(self):
    for day in (date(2027, 1, 7), date(2027, 7, 1), date(2027, 3, 28), date(2027, 10, 31)):
      start = bulldogs.start_of(day, bulldogs.OPENS, NOW)
      self.assertEqual(bulldogs.to_local(start).time(), bulldogs.OPENS, day)
      self.assertEqual(bulldogs.to_local(start).date(), day)


class TapsTest(unittest.TestCase):
  def come(self, book, user_db, day=THURSDAY, now=NOW, **more):
    start = bulldogs.start_of(day, bulldogs.OPENS, now)
    return bulldogs.come(book, day, user_db, start, now, **more)

  def test_the_first_tap_calls_it_and_the_next_ones_are_in(self):
    book = Paper()
    evening_db, called = self.come(book, REX)
    self.assertTrue(called)
    self.assertEqual((evening_db.user_key, evening_db.what, evening_db.why), (REX.key, '', ''))
    evening_db, called = self.come(book, FIDO, now=NOW + timedelta(hours=1))
    self.assertFalse(called)
    self.assertEqual(evening_db.going_keys, [REX.key, FIDO.key])
    # The same tap twice.
    self.come(book, FIDO)
    self.assertEqual(book.get(THURSDAY).going_keys, [REX.key, FIDO.key])
    self.assertEqual(book.get(THURSDAY).created, NOW)

  def test_the_last_one_who_leaves_takes_it_with_them(self):
    book = Paper(evening(THURSDAY, REX, FIDO))
    bulldogs.leave(book, THURSDAY, LAIKA, NOW)
    bulldogs.leave(book, THURSDAY, REX, NOW)
    self.assertEqual(book.get(THURSDAY).going_keys, [FIDO.key])
    bulldogs.leave(book, THURSDAY, FIDO, NOW)
    self.assertEqual(book.all(), [])
    bulldogs.leave(book, THURSDAY, FIDO, NOW)  # nothing to leave

  def test_a_week_to_say_that_they_were_there_too(self):
    start = at(THURSDAY, 21)
    evening_db = evening(THURSDAY, REX)
    late = start + bulldogs.LATE + timedelta(minutes=1)
    self.assertTrue(bulldogs.can_answer(FIDO, evening_db, start + bulldogs.LATE))
    self.assertFalse(bulldogs.can_answer(FIDO, evening_db, late))
    self.assertFalse(bulldogs.can_answer(CAT, evening_db, NOW))
    book = Paper(evening_db)
    self.assertEqual(self.come(book, FIDO, now=late), (None, False))
    bulldogs.leave(book, THURSDAY, REX, late)
    self.assertEqual(book.get(THURSDAY).going_keys, [REX.key])
    # One from last summer that somebody has just put up.
    old = evening(date(2026, 7, 2), REX, created=NOW)
    self.assertTrue(bulldogs.can_answer(FIDO, old, NOW + timedelta(days=6)))

  def test_called_off_and_back(self):
    book = Paper(evening(THURSDAY, REX, FIDO))
    self.assertTrue(bulldogs.call_off(book, THURSDAY, OWNER, NOW))
    self.assertIsNone(bulldogs.get(book, THURSDAY))
    self.assertEqual(bulldogs.everything(book), [])
    self.assertIsNone(bulldogs.call_off(book, THURSDAY, REX, NOW))
    # Only whoever did it takes it back.
    nothing = (None, False)
    self.assertEqual(bulldogs.back_on(book, THURSDAY, REX, NOW), nothing)
    evening_db, heard = bulldogs.back_on(book, THURSDAY, OWNER, NOW + timedelta(minutes=1))
    self.assertEqual((evening_db.going_keys, heard), ([REX.key, FIDO.key], False))
    self.assertEqual(bulldogs.get(book, THURSDAY), evening_db)
    self.assertEqual(bulldogs.back_on(book, THURSDAY, OWNER, NOW), nothing)
    # After QUIET the others have heard that it was off.
    bulldogs.call_off(book, THURSDAY, OWNER, NOW)
    self.assertTrue(bulldogs.back_on(book, THURSDAY, OWNER, NOW + bulldogs.QUIET)[1])
    # A new one on a day that was called off starts from nothing.
    bulldogs.call_off(book, THURSDAY, REX, NOW)
    evening_db, called = self.come(book, LAIKA)
    self.assertEqual((called, evening_db.going_keys), (True, [LAIKA.key]))

  def test_the_form_changes_only_what_it_says(self):
    book = Paper(evening(THURSDAY, REX, FIDO, why='Rain'))
    start = at(THURSDAY, 20)
    evening_db, before = bulldogs.change(book, THURSDAY, {'starts_at': start})
    self.assertEqual((before, evening_db.starts_at), (at(THURSDAY, 21), start))
    self.assertEqual((evening_db.why, len(evening_db.going_keys)), ('Rain', 2))
    bulldogs.change(book, THURSDAY, {}, came=[LAIKA.key, FIDO.key], missed=[REX.key])
    self.assertEqual(book.get(THURSDAY).going_keys, [FIDO.key, LAIKA.key])
    # Somebody was there.
    bulldogs.change(book, THURSDAY, {}, missed=[FIDO.key, LAIKA.key])
    self.assertEqual(book.get(THURSDAY).going_keys, [FIDO.key, LAIKA.key])
    self.assertEqual(bulldogs.change(book, FRIDAY, {'why': 'x'}), (None, None))


class FoodTest(unittest.TestCase):
  """The door on the right."""

  def test_a_day_has_a_page_for_each_door(self):
    for door in bulldogs.DOORS:
      page = '2027-01-07-' + door if door else '2027-01-07'
      self.assertEqual(bulldogs.page_of(THURSDAY, door), page)
      self.assertEqual(bulldogs.read_page(page), (THURSDAY, door))
      evening_db = evening(THURSDAY, REX, door=door)
      self.assertEqual(
        (bulldogs.day_of(evening_db), bulldogs.door_of(evening_db)), (THURSDAY, door)
      )
    for wrong in ('', 'food', '-food', '2027-01-07-beer', '2027-13-07', '2027-01-07-food-food'):
      self.assertRaises(ValueError, bulldogs.read_page, wrong)

  def test_one_door_leaves_the_other_alone(self):
    book, start = Paper(evening(THURSDAY, REX, why='Rain')), at(THURSDAY, 20)
    meal, called = bulldogs.come(book, THURSDAY, FIDO, start, NOW, door='food')
    self.assertEqual((called, meal.starts_at, meal.going_keys), (True, start, [FIDO.key]))
    bulldogs.come(book, THURSDAY, REX, start, NOW, door='food')
    bulldogs.change(book, THURSDAY, {'why': 'Snow'}, door='food')
    bulldogs.leave(book, THURSDAY, REX, NOW, door='food')
    self.assertEqual((book.get(THURSDAY).why, book.get(THURSDAY, 'food').why), ('Rain', 'Snow'))
    self.assertEqual(book.get(THURSDAY).going_keys, [REX.key])
    self.assertEqual(book.get(THURSDAY, 'food').going_keys, [FIDO.key])
    bulldogs.call_off(book, THURSDAY, FIDO, NOW, door='food')
    self.assertEqual([bulldogs.door_of(db) for db in bulldogs.everything(book)], [''])
    self.assertEqual(bulldogs.back_on(book, THURSDAY, FIDO, NOW), (None, False))
    self.assertTrue(bulldogs.back_on(book, THURSDAY, FIDO, NOW, door='food')[0])
    bulldogs.leave(book, THURSDAY, FIDO, NOW, door='food')
    self.assertEqual(book.all(), [book.get(THURSDAY)])

  def test_when_we_eat(self):
    week, saturday = timedelta(days=7), THURSDAY + timedelta(days=2)
    when = lambda day, *book, door='food': bulldogs.mealtime(book, day, door)
    for door, other, weekend in (
      ('food', 20, 20),
      ('coffee', 17, 11),
      ('brunch', 12, 12),
      ('work', 10, 12),
    ):
      found = when(THURSDAY, door=door), when(saturday, door=door)
      self.assertEqual(found, (time(other), time(weekend)), door)
    # When it was the last time on that day of the week, whatever the pub did.
    before = [
      evening(THURSDAY - week, REX, hour=20, minute=30, door='food'),
      evening(THURSDAY - 2 * week, REX, hour=15, door='food'),
      evening(THURSDAY - week, REX, hour=22),
    ]
    self.assertEqual(when(THURSDAY, *before), time(20, 30))
    self.assertEqual(when(THURSDAY, *before, door='brunch'), time(12))
    self.assertEqual(when(FRIDAY, *before), time(20))
    # An hour before the beers of that day, to be there in time.
    self.assertEqual(when(THURSDAY, *before, evening(THURSDAY, REX, hour=21)), time(20))
    self.assertEqual(when(FRIDAY, *before, evening(THURSDAY, REX, hour=21)), time(20))
    # Nobody has brunch or a coffee by the beers.
    beers = evening(THURSDAY, REX, hour=21)
    self.assertEqual(when(THURSDAY, beers, door='brunch'), time(12))
    self.assertEqual(when(THURSDAY, beers, door='coffee'), time(17))
    # And the beers don't start when we eat.
    self.assertEqual(bulldogs.usual(before, THURSDAY), time(22))
    self.assertEqual(bulldogs.usual(before[:2], THURSDAY), bulldogs.OPENS)

  def test_its_hour_says_what_it_is(self):
    for hour, minute, mat, name in (
      (11, 0, 'brunch', 'Brunch'),
      (12, 30, 'brunch', 'Brunch'),
      (17, 30, 'brunch', 'Brunch'),
      (18, 0, 'burger', 'Burger'),
      (23, 30, 'burger', 'Burger'),
    ):
      meal = evening(THURSDAY, REX, hour=hour, minute=minute, door='food')
      born = user(7, 'Balto', birthday=date(1990, 1, 7))
      for now in (at(THURSDAY, 9), at(FRIDAY, 9)):
        self.assertEqual(bulldogs.label(meal, [REX, born], now), (mat, name), (hour, minute))
      meal.why = 'We won'
      self.assertEqual(bulldogs.label(meal, [REX], NOW, hush=True), (mat, 'We won'))

  def test_the_rest_of_the_doors_say_what_they_are(self):
    for door, hour, mat, name in (
      ('coffee', 11, 'coffee', 'Καφές'),
      ('coffee', 21, 'coffee', 'Καφές'),
      ('work', 10, 'work', 'Workspace'),
      ('brunch', 12, 'brunch', 'Brunch'),
      ('brunch', 20, 'brunch', 'Brunch'),
    ):
      one = evening(THURSDAY, REX, hour=hour, door=door)
      self.assertEqual(bulldogs.label(one, [REX], NOW), (mat, name), (door, hour))

  def test_a_meal_stays_for_the_day(self):
    meal = evening(THURSDAY, REX, hour=14, door='food')
    for hour, news, said in (
      (12, True, 'Σήμερα'),
      (14, True, 'Τώρα'),
      (16.9, True, 'Τώρα'),
      (17, False, 'Σήμερα'),
    ):
      now = at(THURSDAY, hour)
      self.assertTrue(bulldogs.is_coming(meal, now), hour)
      self.assertEqual(bulldogs.is_news(meal, now), news, hour)
      self.assertEqual(bulldogs.when_text(meal, now), said, hour)
    late = evening(THURSDAY, REX, hour=20, door='food')
    self.assertEqual(bulldogs.when_text(late, NOW), 'Απόψε')
    # One in the small hours too, when the pub is still open.
    book = [late, evening(THURSDAY, REX)]
    self.assertEqual(bulldogs.coming(book, at(THURSDAY, 25)), book)
    self.assertEqual(bulldogs.older(book, at(FRIDAY, 12)), book[::-1])

  def test_what_has_started_fades(self):
    coffee = evening(THURSDAY, REX, hour=11, door='coffee')
    meal = evening(THURSDAY, REX, hour=20, door='food')
    other = evening(FRIDAY, REX, hour=11, door='coffee')
    fades = lambda one, hour, *book: bulldogs.faded(one, [one, *book], at(THURSDAY, hour))
    self.assertEqual([fades(coffee, hour) for hour in (10, 11, 13, 15, 23)], [0, 0, 0.5, 1, 1])
    # All of it, once the next one of that day has started and not before.
    brunch = evening(THURSDAY, REX, hour=12, door='brunch')
    self.assertEqual(fades(coffee, 11.5, brunch), fades(coffee, 11.5))
    self.assertEqual((fades(coffee, 12, brunch), fades(brunch, 12, coffee)), (1, 0))
    self.assertEqual(fades(meal, 21, coffee, other), 0.25)

  def test_the_glasses_are_for_beers(self):
    older = [
      evening(THURSDAY - timedelta(days=n + 1), REX, door='' if n % 2 else 'food') for n in range(4)
    ]
    older[0].going_keys.append(FIDO.key)
    shelf = bulldogs.shelf([REX, FIDO], older)
    self.assertEqual([(glass.came, glass.of) for glass in shelf], [(2, 2), (0, 2)])

  def test_the_levels_are_for_beers(self):
    week = timedelta(days=7)
    beers = [evening(FRIDAY - week * n, REX, FIDO) for n in range(1, 4)]
    meals = [evening(FRIDAY - week * n, REX, LAIKA, hour=14, door='food') for n in range(1, 12)]
    older = bulldogs.older(beers + meals, NOW)
    found = {one.user.nickname: one for one in bulldogs.standings([REX, FIDO, LAIKA], older)}
    levels = {name: (one.level, one.came) for name, one in found.items()}
    self.assertEqual(levels, {'Rex': (3, 3), 'Fido': (3, 3), 'Laika': (1, 0)})
    # Whoever only eats is nobody that the others still have to have a beer with.
    self.assertEqual(found['Rex'].strangers, [])

  def test_the_menu(self):
    text = """
      Burgers
      The one with the bone

      Two of them

      https://www.example.com/menu
      Brunch
      Eggs, sunny side up\r
        Toast
      https://www.example.com/menu
      """
    day = date(2026, 12, 31)
    menu = bulldogs.menu('The Pan & the Fork', text, day)
    self.assertEqual((menu.name, menu.day), ('The Pan & the Fork', day))
    self.assertEqual(
      menu.groups,
      [('Burgers', ['The one with the bone']), ('Brunch', ['Eggs, sunny side up', 'Toast'])],
    )
    self.assertEqual(menu.links, ['https://www.example.com/menu'])
    # Only the name over the door, only what they cook, and nothing.
    self.assertEqual(bulldogs.menu('The Pan').groups, [])
    self.assertEqual(bulldogs.menu('', 'Burgers\nOne').name, '')
    self.assertIsNone(bulldogs.menu(''))

  def test_its_name_is_on_two_lines(self):
    for name, lines in (
      ('Burgers', ('Burgers', '')),
      ('', ('', '')),
      ('The Pan & the Fork', ('The Pan &', 'the Fork')),
      ('The Bone', ('The', 'Bone')),
      ('A very long name for a door', ('A very long', 'name for a door')),
    ):
      self.assertEqual(bulldogs.on_two_lines(name), lines)


class WhoMayTest(unittest.TestCase):
  def test_who_is_in(self):
    self.assertTrue(all(map(bulldogs.can_see, (REX, OWNER, ADMIN))))
    self.assertFalse(any(map(bulldogs.can_see, (CAT, None, user(9, active=False)))))
    self.assertEqual([bulldogs.is_member(db) for db in (REX, ADMIN)], [True, False])
    self.assertEqual([bulldogs.runs(db) for db in (REX, OWNER, ADMIN)], [False, True, True])

  def may(self, check, now, *who):
    evening_db = evening(THURSDAY, REX, FIDO)
    return [bool(check(user_db, evening_db, *now)) for user_db in who]

  def test_until_its_over_any_member_changes_it(self):
    everybody = REX, FIDO, LAIKA, OWNER, ADMIN, CAT
    tonight, after = at(THURSDAY, 27), at(THURSDAY, 30)
    self.assertEqual(self.may(bulldogs.can_change, [tonight], *everybody), [True] * 5 + [False])
    fixers = [True, False, False, True, True, False]
    self.assertEqual(self.may(bulldogs.can_change, [after], *everybody), fixers)
    self.assertEqual(self.may(bulldogs.can_fix, [], *everybody), fixers)

  def test_who_was_there_and_what_was_said_only_from_its_start_on(self):
    everybody = REX, FIDO, LAIKA, OWNER, ADMIN, CAT
    for check, who in (
      (bulldogs.can_tick, [True, False, False, True, True, False]),
      (bulldogs.can_write, [True, True, False, True, True, False]),
    ):
      self.assertEqual(self.may(check, [NOW], *everybody), [False] * 6)
      for now in (at(THURSDAY, 21), at(THURSDAY, 24 * 30)):
        self.assertEqual(self.may(check, [now], *everybody), who)


class PageTest(unittest.TestCase):
  def setUp(self):
    self.regulars = [REX, FIDO, LAIKA, OWNER]

  def why(self, evening_db, now=NOW, regulars=None, **more):
    return bulldogs.reason(evening_db, regulars or self.regulars, now, **more)

  def test_there_is_always_a_reason(self):
    evening_db = evening(THURSDAY, REX)
    self.assertEqual(self.why(evening_db), 'Επειδή είναι Πέμπτη')
    self.assertEqual(self.why(evening_db, at(FRIDAY, 12)), 'Επειδή ήταν Πέμπτη')
    born = user(7, 'Balto', birthday=date(1990, 1, 7))
    regulars = [*self.regulars, born]
    self.assertEqual(self.why(evening_db, regulars=regulars), 'Γενέθλια: Balto')
    self.assertEqual(bulldogs.kind_of(evening_db, regulars), bulldogs.PARTY)
    self.assertEqual(bulldogs.kind_of(evening_db, self.regulars), bulldogs.BEERS)
    # Theirs wins, then what they say it is.
    evening_db.what = bulldogs.MEETING
    self.assertEqual(self.why(evening_db, regulars=regulars), 'Meeting')
    evening_db.why = 'Who owes a round'
    self.assertEqual(self.why(evening_db, regulars=regulars), 'Who owes a round')
    evening_db.what, evening_db.why = bulldogs.BEERS, ''
    self.assertEqual(self.why(evening_db), 'Επειδή είναι Πέμπτη')

  def test_as_dogs_we_have_seven_a_year(self):
    born = user(7, 'Balto', birthday=date(1990, 1, 7))
    first = date(2027, 1, 1)
    year = [first + timedelta(days=n) for n in range(365)]
    found = [day for day in year if bulldogs.dog_birthdays_on(day, [born, REX])]
    self.assertEqual(
      [(day.month, day.day) for day in found],
      [(2, 28), (4, 21), (6, 13), (8, 4), (9, 25), (11, 16)],
    )
    # On the seventh, their real one, they are one of us.
    self.assertEqual(bulldogs.birthdays_on(THURSDAY, [born, REX]), [born])
    self.assertEqual(bulldogs.dog_birthdays_on(THURSDAY, [born, REX]), [])

  def test_the_days_are_those_of_their_own_page(self):
    """Everybody's own worlds count the years of a dog too (worlds.py)."""
    for birthday in (date(1990, 1, 7), date(1988, 2, 29), date(1979, 12, 31)):
      born = user(7, 'Balto', birthday=birthday)
      life = worlds.Life(datetime.combine(birthday, time(12)), NOW)
      theirs = {
        panta_rhei.to_local(life.at(worlds._dog(years))).date()
        for years in range(1, 60 * worlds.DOG)
      }
      for n in range(3 * 366):
        day = THURSDAY + timedelta(days=n)
        ours = [*bulldogs.birthdays_on(day, [born]), *bulldogs.dog_birthdays_on(day, [born])]
        self.assertEqual(len(ours), day in theirs, (birthday, day))

  def test_the_reason_can_be_a_dog(self):
    def label(*regulars, now=NOW, **said):
      evening_db.populate(**{'what': '', 'why': '', **said})
      return bulldogs.label(evening_db, [*self.regulars, *regulars], now)

    evening_db = evening(THURSDAY, REX)
    balto = user(7, 'Balto', birthday=date(1990, 11, 16))
    togo = user(8, 'Togo', birthday=date(1985, 8, 3))
    hachi = user(9, 'Hachi', birthday=date(1980, 1, 7))
    both = (bulldogs.BONE, 'Σκυλίσια γενέθλια: Balto, Togo')
    self.assertEqual(label(balto, togo), both)
    self.assertEqual(label(balto, hachi), (bulldogs.PARTY, 'Γενέθλια: Hachi'))
    # They can make it a party, and it is still for the same two. The form starts with beers.
    self.assertEqual(label(balto, togo, what=bulldogs.PARTY), both)
    self.assertEqual(label(what=bulldogs.PARTY), (bulldogs.PARTY, 'Γιορτή'))
    self.assertEqual(bulldogs.kind_of(evening(THURSDAY, REX), [balto]), bulldogs.BEERS)
    # Any other reason comes first, and has the beer mat of what they said it is.
    self.assertEqual(label(balto, why='It rained'), (bulldogs.BEERS, 'It rained'))
    self.assertEqual(label(balto, what=bulldogs.MEETING), (bulldogs.MEETING, 'Meeting'))
    # The morning after, only those who were there have had one.
    after = at(FRIDAY, 12)
    self.assertEqual(label(balto, togo, now=after), (bulldogs.BEERS, 'Επειδή ήταν Πέμπτη'))
    evening_db.going_keys.append(togo.key)
    self.assertEqual(label(balto, togo, now=after), (bulldogs.BONE, 'Σκυλίσια γενέθλια: Togo'))

  def test_the_days_ahead_at_the_start_of_a_line(self):
    said = [bulldogs.day_text(THURSDAY + timedelta(days=n), NOW) for n in range(4)]
    self.assertEqual(said, ['Απόψε', 'Αύριο', 'Σάββατο', 'Κυριακή'])

  def test_whoever_doesnt_hear_of_the_summits(self):
    evening_db = evening(THURSDAY, REX, what=bulldogs.SUMMIT, why='The next one', note='Far away')
    self.assertEqual(bulldogs.said(evening_db), (bulldogs.SUMMIT, 'The next one', 'Far away'))
    self.assertEqual(bulldogs.said(evening_db, hush=True), ('', '', ''))
    self.assertEqual(bulldogs.kind_of(evening_db, self.regulars, hush=True), bulldogs.BEERS)
    self.assertEqual(self.why(evening_db, hush=True), 'Επειδή είναι Πέμπτη')
    # The rest is the same for everybody.
    evening_db = evening(THURSDAY, REX, what=bulldogs.PARTY, why='We won')
    self.assertEqual(bulldogs.said(evening_db, hush=True), (bulldogs.PARTY, 'We won', ''))

  def test_when_as_somebody_would_say_it(self):
    said = lambda evening_db, now=NOW: bulldogs.when_text(evening_db, now)
    self.assertEqual(said(evening(THURSDAY, REX)), 'Απόψε')
    self.assertEqual(said(evening(THURSDAY, REX, hour=14), at(THURSDAY, 12)), 'Σήμερα')
    self.assertEqual(said(evening(THURSDAY, REX), at(THURSDAY, 22)), 'Τώρα')
    self.assertEqual(said(evening(FRIDAY, REX)), 'Αύριο')
    self.assertEqual(said(evening(date(2027, 1, 9), REX)), 'Σάββατο 9 Ιανουαρίου')
    # An old one says its year too.
    self.assertIn('2026', said(evening(date(2026, 7, 2), REX)))

  def test_the_next_one_first_and_then_the_last_one_first(self):
    days = [THURSDAY + timedelta(days=n) for n in (9, -3, 0, -8, 1)]
    book = [evening(day, REX) for day in days]
    of = lambda dbs: [(bulldogs.day_of(db) - THURSDAY).days for db in dbs]
    self.assertEqual(of(bulldogs.coming(book, NOW)), [0, 1, 9])
    self.assertEqual(of(bulldogs.older(book, NOW)), [-3, -8])

  def test_the_shelf(self):
    founder = user(8, 'Hachi', founder=True)
    older = [evening(THURSDAY - timedelta(days=n + 1), FIDO, OWNER) for n in range(12)]
    older[0].going_keys.append(LAIKA.key)
    older[11].going_keys.append(REX.key)  # too long ago to count
    shelf = bulldogs.shelf([REX, FIDO, LAIKA, founder, OWNER], older)
    self.assertEqual(
      [(glass.user.nickname, glass.came, glass.of) for glass in shelf],
      [('Top', 10, 10), ('Hachi', 0, 10), ('Fido', 10, 10), ('Laika', 1, 10), ('Rex', 0, 10)],
    )
    self.assertEqual({glass.of for glass in bulldogs.shelf([REX, FIDO], older[:3])}, {3})
    self.assertEqual({glass.of for glass in bulldogs.shelf([REX, FIDO], [])}, {0})

  def stand(self, user_db, evenings, crew=(REX, FIDO, LAIKA)):
    """Where they stand after these: who was at each one, the first one first. The third is
    which of them made a local of them."""
    first = THURSDAY - timedelta(days=len(evenings))
    older = [evening(first + timedelta(days=n), *who) for n, who in enumerate(evenings)][::-1]
    found = bulldogs.standings(list(crew), older)
    one = next(one for one in found if one.user == user_db)
    since = (one.since - first).days + 1 if one.since else None
    return one.level, one.came, since, [db.nickname for db in one.strangers]

  def test_every_level_takes_one_more_evening_than_the_last(self):
    levels = [self.stand(REX, [(REX,)] * n)[0] for n in range(13)]
    self.assertEqual(levels, [1, 2, 2, 3, 3, 3, 4, 4, 4, 4, 5, 5, 5])
    # Only the ones they were at.
    self.assertEqual(self.stand(REX, [(FIDO,)] * 5 + [(REX, FIDO)])[:2], (2, 1))
    self.assertEqual(self.stand(REX, []), (1, 0, None, []))

  def test_a_local_knows_everyone(self):
    both, laika = (REX, FIDO), (LAIKA,)
    self.assertEqual(self.stand(REX, [both] * 10), (5, 10, 10, []))
    # Laika was there on another night: no graduation before they meet.
    self.assertEqual(self.stand(REX, [both] * 8 + [laika] + [both] * 3), (4, 11, None, ['Laika']))
    met = [both] * 8 + [laika] + [both] * 3 + [(LAIKA, REX)]
    self.assertEqual(self.stand(REX, met), (5, 12, 13, []))
    self.assertEqual(self.stand(FIDO, met), (4, 11, None, ['Laika']))
    # Until nobody has seen Laika there for ten evenings, or Laika has left the club.
    self.assertEqual(self.stand(REX, [laika] + [both] * 9), (4, 9, None, ['Laika']))
    self.assertEqual(self.stand(REX, [laika] + [both] * 10), (5, 10, 11, []))
    self.assertEqual(self.stand(REX, [both] * 9 + [laika, both], crew=[REX, FIDO])[0], 5)
    # Whoever is new after that changes nothing.
    self.assertEqual(self.stand(REX, [both] * 10 + [laika] * 3), (5, 10, 10, ['Laika']))

  def test_the_order_of_the_levels_and_their_god(self):
    older = [evening(THURSDAY - timedelta(days=n + 1), FIDO, OWNER) for n in range(12)]
    older[3].going_keys.append(LAIKA.key)
    of = lambda god_db: [
      (one.user.nickname, one.level)
      for one in bulldogs.standings([REX, FIDO, LAIKA, OWNER], older, god_db)
    ]
    self.assertEqual(of(None), [('Top', 5), ('Fido', 5), ('Laika', 2), ('Rex', 1)])
    # Whoever has their name in the drink, whether they come or not, or aren't a regular at all.
    self.assertEqual(of(REX), [('Top', 5), ('Fido', 5), ('Laika', 2), ('Rex', 6)])
    self.assertEqual(of(ADMIN)[-1:] + of(ADMIN)[:1], [('Root', 6), ('Top', 5)])
    self.assertEqual(len(of(FIDO)), 4)

  def test_the_pub_on_a_map(self):
    pub = bulldogs.pub('The Fox & the Barrel, Made-up Street 12, Town')
    self.assertEqual(pub.name, 'The Fox & the Barrel')
    self.assertTrue(pub.url.endswith('query=The+Fox+%26+the+Barrel%2C+Made-up+Street+12%2C+Town'))
    self.assertEqual(bulldogs.pub('The Fox').name, 'The Fox')
    self.assertIsNone(bulldogs.pub(''))

  @mock.patch.object(bulldogs, 'admins', lambda: [user(10, 'Laika', admin=True), ADMIN])
  def test_our_own_drink(self):
    crew = [user(8, '🐶'), user(9, 'Dr. Rex'), REX, LAIKA]
    of = lambda name: getattr(bulldogs.drink(crew, name).of, 'nickname', None)
    for name in ('Cuba Laika', 'cuba LAIKA', 'Κούμπα Λάικα', 'Laika’s own'):
      self.assertEqual(of(name), 'Laika', name)
    self.assertEqual((of('Cuba Rex'), of('Cuba Dr. Rex')), ('Rex', 'Dr. Rex'))
    # An admin is in there too, after the regulars.
    self.assertEqual(of('Cuba Root'), 'Root')
    self.assertEqual(bulldogs.drink(crew, 'Cuba Laika').of, LAIKA)
    for name in ('Cuba Libre', 'Cuba Laikaki', '🐶'):
      self.assertIsNone(of(name), name)
    self.assertIsNone(bulldogs.drink(crew, ''))
    inside = lambda recipe: bulldogs.drink(crew, 'Cuba Rex', recipe).inside
    self.assertEqual(inside('Rum, cola,a bone'), ['Rum', 'cola', 'a bone'])
    self.assertEqual(inside('Rum, two paws\n\n cola \n'), ['Rum, two paws', 'cola'])
    self.assertEqual(inside(''), [])

  def test_all_that_it_can_be_is_drawn_and_in_every_language(self):
    meals = [(key, name) for key, name, _until in bulldogs.MEALS]
    for key, name in (*bulldogs.WHAT, *meals, (bulldogs.BONE, '')):
      self.assertTrue(
        os.path.exists(os.path.join(MAIN, 'static', 'img', 'bulldogs', key + '.svg')), key
      )
      if not name.isascii():
        for lang, words in i18n.WORDS.items():
          self.assertIn(name, words, lang)


if __name__ == '__main__':
  unittest.main()
