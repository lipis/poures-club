"""The teams (teams.py): the roles, the days, the record and what the board says. Their
pages are in app_test.py."""

import os
import re
import sys
import unittest
import zipfile
from collections import namedtuple
from datetime import date
from datetime import datetime
from datetime import timedelta

# config reads this once, when it is first imported: see tests/app_test.py.
os.environ['POURES_TESTING'] = '1'
MAIN = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'main')
sys.path.insert(0, MAIN)

import flags  # noqa: E402
import i18n  # noqa: E402
import model  # noqa: E402
import teams  # noqa: E402

TODAY = date(2026, 12, 27)
Played = namedtuple('Played', 'date result elo_diff')


def days(*pairs):
  """The periods between these days, written 'month-day' of 2026 or whole."""

  def day(text):
    return date.fromisoformat(text if len(text) > 5 else '2026-' + text) if text else None

  return [model.Period(since=day(since), until=day(until)) for since, until in pairs]


def rows(*pairs):
  return [(one.since, one.until) for one in days(*pairs)]


def job(*pairs, sport='tennis', role='main'):
  contract_db = model.Contract(
    id='ref',
    user_key=model.User(id=1).key,
    worker_key=model.User(id=2).key,
    sport=sport,
    role=role,
    periods=days(*pairs),
  )
  return teams.Job(contract_db, worker_db=model.User(id=2))


def played(*matches):
  """Matches as control.player.played_matches() has them, the newest first."""
  return [Played(days((day, ''))[0].since, result, elo) for day, result, elo in matches]


class DaysTest(unittest.TestCase):
  def test_hired_and_gone(self):
    mine = teams.started([], TODAY)
    self.assertEqual(mine, days(('12-27', '')))
    self.assertEqual(teams.ended(days(('03-01', '')), TODAY), days(('03-01', '12-27')))

  def test_whoever_comes_back_starts_a_new_period(self):
    before = days(('01-10', '06-30'))
    self.assertEqual(teams.started(before, TODAY), days(('01-10', '06-30'), ('12-27', '')))
    # Unless they had left only today or yesterday: then they never did.
    for left in ('12-26', '12-27'):
      self.assertEqual(teams.started(days(('01-10', left)), TODAY), days(('01-10', '')))
    self.assertEqual(before, days(('01-10', '06-30')))

  def test_days_go_as_far_back_as_anybody_likes(self):
    self.assertEqual(
      teams.checked(rows(('12-01', ''), ('2009-05-01', '2012-05-01')), TODAY),
      days(('2009-05-01', '2012-05-01'), ('12-01', '')),
    )
    # Leaving and coming back on the same day is fine, and so is a single day.
    same_day = rows(('01-01', '05-05'), ('05-05', '05-05'), ('05-05', ''))
    self.assertEqual(len(teams.checked(same_day, TODAY)), 3)

  def test_what_can_not_be(self):
    for wrong, why in (
      (rows(('', '05-05')), 'πρόσληψη'),
      (rows(('2027-01-01', '')), 'μέχρι σήμερα'),
      (rows(('12-01', '2027-01-01')), 'μέχρι σήμερα'),
      (rows(('0202-01-01', '')), 'ημερομηνία'),
      (rows(('05-05', '05-04')), 'πριν έρθει'),
      (rows(('01-01', '05-05'), ('05-04', '')), 'πάνω στην άλλη'),
      # Nobody comes back who hasn't left.
      (rows(('01-01', ''), ('05-05', '')), 'πάνω στην άλλη'),
    ):
      with self.assertRaisesRegex(ValueError, why) as caught:
        teams.checked(wrong, TODAY)
      self.assertIn(str(caught.exception), i18n.EN)


class RecordTest(unittest.TestCase):
  def test_only_the_matches_of_their_days_count(self):
    matches = played(
      ('12-01', 'win', 12.0),
      ('08-01', 'loss', -50.0),
      ('06-30', 'draw', 1.5),
      ('01-10', 'loss', -4.0),
      ('01-09', 'win', 30.0),
    )
    periods = days(('01-10', '06-30'), ('11-01', ''))
    self.assertEqual(teams.record(matches, periods), teams.Record(1, 1, 1, 9.5))
    self.assertIsNone(teams.record(matches, days(('12-20', ''))))

  def test_the_coaches_have_a_ranking(self):
    first, second = job(('01-01', '')), job(('01-01', ''))
    twice, before = job(('06-01', ''), role='second'), job(('01-01', '05-31'))
    agent, runner = job(('01-01', ''), role='agent'), job(('01-01', ''), sport='marathon')
    nobody_yet = job(('12-26', ''))
    records = {
      first: teams.Record(1, 3, 0, -20.5),
      second: teams.Record(5, 1, 2, 30.0),
      twice: teams.Record(4, 0, 0, 25.0),
      before: teams.Record(1, 1, 1, 6.0),
      agent: teams.Record(9, 0, 0, 99.0),
    }
    everybody = [[first], [second], [twice, before], [agent], [runner], [nobody_yet]]
    people = [
      teams.person_of(model.User(id=number), jobs) for number, jobs in enumerate(everybody, 1)
    ]
    offer = job()
    people.append(teams.Person('tennis', 'main', [], offer=offer))
    # Whoever has no match in their days has no place, and neither has anybody but a coach.
    places = teams.ranking(people, records.get)
    self.assertEqual(
      {key.id(): place for key, place in places.items()},
      {
        3: (1, teams.Record(5, 1, 1, 31.0)),
        2: (2, teams.Record(5, 1, 2, 30.0)),
        1: (3, teams.Record(1, 3, 0, -20.5)),
      },
    )
    self.assertEqual(teams.ranking(people, lambda one: None), {})

  def test_the_board_speaks_after_three_losses(self):
    main = job(('11-01', ''))
    losses = [('12-20', 'loss', -9.0), ('12-12', 'loss', -8.0), ('12-05', 'loss', -7.0)]
    older = [('11-20', 'win', 9.0)]
    self.assertIs(teams.supported([main], played(*losses, *older)), main)
    self.assertIsNone(teams.supported([main], played(*losses[:2], *older)))
    # One win and it is over. A draw changes nothing, as in the player's form.
    self.assertIsNone(teams.supported([main], played(('12-21', 'win', 9.0), *losses)))
    draw = ('12-10', 'draw', 0.0)
    self.assertIs(teams.supported([main], played(*losses[:2], draw, losses[2])), main)
    self.assertIsNone(teams.supported([main], played(*losses[:2], draw, *older)))
    # Not for losses from before they came, or after they left, or in another sport.
    self.assertIsNone(teams.supported([job(('12-10', ''))], played(*losses)))
    self.assertIsNone(teams.supported([job(('11-01', '12-21'))], played(*losses)))
    self.assertIsNone(teams.supported([job(('11-01', ''), sport='cycling')], played(*losses)))

  def test_a_farewell_is_up_for_a_week(self):
    self.assertEqual(teams.farewells([job(('01-01', ''))], TODAY), [])
    for left, is_up in (('12-27', True), ('12-21', True), ('12-20', False), ('2025-12-27', False)):
      one = job(('2024-01-01', left))
      self.assertEqual(teams.farewells([one], TODAY), [one] if is_up else [], left)


class FlagsTest(unittest.TestCase):
  def test_every_flag_can_be_drawn(self):
    with open(os.path.join(MAIN, 'static', 'src', 'style', 'flags.css'), encoding='utf-8') as css:
      rules = set(re.findall(r'\.fi-([a-z0-9-]+)', css.read()))
    with zipfile.ZipFile(os.path.join(MAIN, 'og', 'flags.zip')) as pictures:
      drawn = {name.removesuffix('.webp') for name in pictures.namelist()}
    keys = [key for key, _ in flags.WORLD]
    self.assertEqual(len(keys), len(set(keys)))
    self.assertEqual(set(keys) - rules, set())
    self.assertEqual(set(keys), drawn)

  def test_what_is_no_flag(self):
    self.assertEqual(flags.clean('JP'), 'jp')  # as Google says where somebody is
    for wrong in ('', None, 'xx', 'jp"><script>'):
      self.assertFalse(flags.clean(wrong))

  def test_whose_flag_is_which(self):
    # The country of a member is where they live, and nobody sees it in the teams.
    bob = model.User(id=1, nickname='Bob', country='dk')
    self.assertEqual(teams.flag_of(bob), flags.OURS)
    self.assertEqual(teams.with_flag(bob), '🥔 Bob')
    bob.tennis_flag = 'ar'
    self.assertEqual(teams.flag_of(bob), 'ar')
    self.assertEqual(teams.with_flag(bob), '🇦🇷 Bob')
    kenji = model.User(id=2, nickname='Kenji', country='jp', outsider=True)
    self.assertEqual(teams.flag_of(kenji), 'jp')
    self.assertEqual(teams.flag_of(model.Contract(country='es')), 'es')
    self.assertEqual(flags.name_of(flags.OURS), flags.OUR_NAME)
    self.assertEqual((flags.name_of('de'), flags.name_of('')), ('Deutschland', ''))


class LooksTest(unittest.TestCase):
  """The sign of whoever has no player."""

  def test_only_whoever_comes_from_outside_has_it(self):
    kenji = model.User(id=2, outsider=True)
    on, over = job(('01-10', '')), job(('01-10', '02-10'))
    for jobs, looks in (([], True), ([on], False), ([over], True), ([on, over], False)):
      self.assertEqual(teams.person_of(kenji, jobs).looks, looks, jobs)
    self.assertFalse(teams.person_of(model.User(id=2, clubs=['tennis']), []).looks)
    # Whoever hasn't signed yet can be anybody.
    offer = teams.Job(model.Contract(id='new', sport='tennis', role='main', name='Pat'))
    self.assertFalse(teams.Person('tennis', 'main', [], offer=offer).looks)

  def test_who_put_themselves_in_the_list(self):
    career = model.Career(sport='tennis', role='agent', walk_on=True)
    self.assertTrue(model.User(id=2, outsider=True, career=career).is_walk_on)
    self.assertFalse(model.User(id=2, career=career).is_walk_on)  # in the lobby again
    self.assertFalse(model.User(id=2, outsider=True).is_walk_on)


class AskedForTest(unittest.TestCase):
  """A seat that somebody asks for themselves."""

  def test_it_is_a_job_only_after_a_yes(self):
    one = job(sport='tennis').db
    self.assertFalse(teams.is_application(one))
    one.applied = True
    self.assertTrue(teams.is_application(one))
    one.refused = True
    self.assertTrue(teams.is_application(one))
    self.assertEqual(teams.state(one), teams.NO)
    self.assertFalse(teams.is_application(self.on(applied=True)))

  def test_the_player_says_yes_to_it(self):
    bob, kenji = model.User(id=1), model.User(id=2, outsider=True)
    one = job(sport='tennis').db
    self.assertEqual((teams.can_sign(bob, one), teams.can_sign(kenji, one)), (False, True))
    one.applied = True
    self.assertEqual((teams.can_sign(bob, one), teams.can_sign(kenji, one)), (True, False))

  def test_who_could_sit_there(self):
    bob = model.User(id=1, active=True, clubs=['tennis'])
    runner = model.User(id=3, active=True, clubs=['marathon'])
    kenji = model.User(id=2, active=True, outsider=True)
    self.assertTrue(teams.can_work(kenji, bob))
    self.assertTrue(teams.can_work(runner, bob))
    for who, whose in (
      (bob, bob),
      (kenji, runner),
      (model.User(id=4, active=True), bob),  # still in the lobby
      (model.User(id=5, active=False, outsider=True), bob),
      (kenji, model.User(id=6, active=False, clubs=['tennis'])),
      (None, bob),
    ):
      self.assertFalse(teams.can_work(who, whose))

  def test_whoever_leaves_can_stay_until_the_player_hears(self):
    now = datetime(2026, 12, 27, 12)
    left = self.on(until='12-27')
    left.changed = now - timedelta(minutes=9)
    self.assertTrue(teams.can_stay(left, now))
    self.assertFalse(teams.can_stay(left, now + timedelta(minutes=2)))
    left.told = teams.LEFT
    self.assertFalse(teams.can_stay(left, now))
    still = self.on()
    still.changed = now
    self.assertFalse(teams.can_stay(still, now))

  def on(self, until='', **more):
    contract_db = job(('01-10', until)).db
    contract_db.populate(**more)
    return contract_db


class RolesTest(unittest.TestCase):
  def test_every_box_has_six_seats(self):
    self.assertEqual(set(teams.SEATS), set(teams.SPORTS))
    for sport, keys in teams.SEATS.items():
      self.assertEqual((len(keys), len(set(keys))), (6, 6), sport)
      self.assertEqual(keys[0], 'main')  # the one that is picked before they pick
      self.assertIn(keys[1], teams.COACHES)  # and the one next to them
    # Each role has a seat somewhere and a place in the list, and nothing else has.
    self.assertEqual({key for keys in teams.SEATS.values() for key in keys}, set(teams.ROLE))
    listed = [key for _, keys in teams.GROUPS for key in keys]
    self.assertEqual(sorted(listed), sorted(role.key for role in teams.ROLES))
    self.assertEqual(teams.GROUPS[0][1], teams.COACHES)

  def test_the_second_coach_sits_next_to_the_first(self):
    first = job(('01-10', ''))
    self.assertEqual(teams.seat_for([], 'tennis', 'main'), 'main')
    self.assertEqual(teams.seat_for([first], 'tennis', 'main'), 'second')
    self.assertEqual(teams.seat_for([first], 'tennis', 'agent'), 'agent')
    # Not when the first has left, or coaches them in something else.
    self.assertEqual(teams.seat_for([job(('01-10', '06-30'))], 'tennis', 'main'), 'main')
    self.assertEqual(teams.seat_for([first], 'cycling', 'main'), 'main')
    first = job(('01-10', ''), sport='cycling')
    self.assertEqual(teams.seat_for([first], 'cycling', 'main'), 'director')
    # Whoever does something that this sport has no seat for coaches.
    self.assertEqual(teams.seat_for([], 'tennis', 'mechanic'), 'main')
    self.assertEqual(teams.seat_for([job(('01-10', ''))], 'tennis', 'mechanic'), 'second')

  def test_every_role_has_its_icon(self):
    icons = os.path.join(MAIN, '..', 'node_modules', 'bootstrap-icons', 'icons')
    if not os.path.isdir(icons):
      self.skipTest('no node_modules')
    for role in [*teams.ROLES, teams.role_of('ball kid')]:
      self.assertTrue(os.path.isfile(os.path.join(icons, role.icon + '.svg')), role.icon)

  def test_a_role_that_is_not_offered_any_more(self):
    self.assertEqual(teams.role_of('Ball kid').name, 'Ball kid')
    self.assertFalse(job(('01-10', ''), role='Ball kid').is_coach)

  def test_every_word_has_its_translation(self):
    said = [*teams.SPORTS.values(), *teams.TALKS, *teams.WANTED, teams.role_of('Ball kid').duty]
    said += [title for title, _ in teams.GROUPS]
    for role in teams.ROLES:
      said += [role.name, role.duty]
    for text in said:
      self.assertIn(text, i18n.EN)

  def test_another_line_every_day(self):
    asked = teams.Job(model.Contract(id='abc', sport='tennis', role='main'))
    self.assertIn(asked.talks, teams.TALKS)
    self.assertIn(teams.of_today(teams.WANTED, 'main'), teams.WANTED)

  def test_addresses_as_google_sees_them(self):
    for one, other in (
      ('Novak.Dinkel@gmail.com', 'novakdinkel@gmail.com'),
      ('novak+coach@googlemail.com', 'novak@gmail.com'),
      (' novak@example.com ', 'NOVAK@example.com'),
    ):
      self.assertEqual(teams.plain(one), teams.plain(other))
    # Elsewhere a dot makes somebody else.
    self.assertNotEqual(teams.plain('no.vak@example.com'), teams.plain('novak@example.com'))


if __name__ == '__main__':
  unittest.main()
