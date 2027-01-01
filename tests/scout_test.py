"""Suggest one (scout.py): who comes first for a seat and for whoever looks for a player,
and why. The pages are in app_test.py."""

import os
import sys
import unittest
from datetime import date
from datetime import timedelta

# config reads this once, when it is first imported: see tests/app_test.py.
os.environ['POURES_TESTING'] = '1'
MAIN = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'main')
sys.path.insert(0, MAIN)

import i18n  # noqa: E402
import model  # noqa: E402
import scout  # noqa: E402
import teams  # noqa: E402
import tennis_profile  # noqa: E402

TODAY = date(2026, 12, 28)


def user(number, rank=0, seen=None, streak=0, clubs=('tennis',), **more):
  """Somebody in the club, with a place on the ranking or not."""
  elo = 1500 if rank else 0
  name = 'Kei %d' % number
  user_db = model.User(id=number, name=name, nickname=name, elo=elo, rank=rank or 9999, **more)
  user_db.clubs, user_db.seen, user_db.streak = list(clubs), seen, streak
  return user_db


def job(user_db, worker_db, role='main', since='2026-01-01'):
  contract_db = model.Contract(
    id='ref-%d' % worker_db.key.id(),
    user_key=user_db.key,
    worker_key=worker_db.key,
    sport='tennis',
    role=role,
    periods=[model.Period(since=date.fromisoformat(since))],
  )
  return teams.Job(contract_db, user_db, worker_db)


def met(user_db, won, lost):
  """How it goes between the player and somebody, from the side of the player."""
  tally = tennis_profile.Tally(won, 0, lost)
  return {user_db.key: tennis_profile.Rival(user_db.key, tally, (won, lost), 0, TODAY)}


def said(ideas):
  return [(idea.who, idea.text.format(**idea.values)) for idea in ideas]


class ForSeatTest(unittest.TestCase):
  def why(self, person, role='main', rivals=()):
    ((_who, text),) = said(scout.for_seat(role, [person], [], dict(rivals)))
    return text

  def test_why_a_member(self):
    first, tenth, runner = user(1, rank=1), user(2, rank=10), user(3, clubs=['marathon', 'poker'])
    people = [teams.person_of(db, []) for db in (first, tenth, runner)]
    self.assertEqual(self.why(people[0]), 'Το No. 1 του club. Κάτι θα ξέρει.')
    self.assertEqual(self.why(people[1]), 'No. 10 στη βαθμολογία.')
    # Whoever wins all the time knows best, also when they are the No. 1.
    self.assertIn('κέρδισε 4 φορές', self.why(people[0], rivals=met(first, 1, 4)))
    self.assertIn('παίξει 6 φορές', self.why(people[1], rivals=met(tenth, 5, 1)))
    # Off the court it's the other clubs that help.
    self.assertIn('Τρέχει', self.why(people[2], 'fitness'))
    self.assertIn('πόκερ', self.why(people[2], 'agent'))
    self.assertIn('Δεν παίζει τένις', self.why(people[2], 'press'))
    self.assertEqual(self.why(people[1], 'press'), 'Η θέση πάει γάντι.')

  def test_why_somebody_from_outside(self):
    coach, kei = user(5, clubs=(), outsider=True), user(6, rank=3)
    free = teams.person_of(coach, [])
    self.assertIn('Χωρίς παίχτη', self.why_staff(free))
    busy = teams.person_of(coach, [job(kei, coach)])
    self.assertEqual(self.why_staff(busy), 'Δουλεύει ήδη με: Kei 6.')
    busy.place, busy.record = 2, teams.Record(5, 3, 2, 31.4)
    self.assertEqual(self.why_staff(busy), 'No. 2 στην κατάταξη προπονητών, +31 Elo.')
    # Nobody boasts about the Elo that somebody lost with them.
    busy.record = teams.Record(5, 1, 4, -20)
    self.assertIn('Δουλεύει ήδη', self.why_staff(busy))
    offer = teams.Job(model.Contract(id='new', sport='tennis', role='main', name='Pat'))
    new = teams.Person('tennis', 'main', [], offer=offer)
    self.assertIn('Δεν έχει υπογράψει', self.why_staff(new))

  def why_staff(self, person):
    ((_who, text),) = said(scout.for_seat('main', [], [person], {}))
    return text

  def test_the_best_first_and_every_reason_once(self):
    crew = [teams.person_of(user(number, rank=number), []) for number in range(1, 9)]
    fits = [teams.person_of(user(20, clubs=(), outsider=True), [])]
    ideas = scout.for_seat('main', crew, fits, {})
    self.assertEqual(len(ideas), scout.MOST)
    self.assertEqual([idea.who for idea in ideas[:3]], [crew[0], fits[0], crew[1]])
    self.assertEqual(len({idea.text for idea in ideas[:3]}), 3)
    self.assertEqual(scout.for_seat('main', [], [], {}), [])


class ForWorkerTest(unittest.TestCase):
  def why(self, user_db, *jobs, finalists=(), **how):
    ((_who, text),) = said(scout.for_worker([user_db], jobs, TODAY, finalists, **how))
    return text

  def test_why_a_player(self):
    coach = user(9, clubs=(), outsider=True)
    recent, long_ago = TODAY - timedelta(3), TODAY - timedelta(40)
    loses = user(1, rank=4, seen=recent, streak=-3)
    self.assertIn('3 ήττες στη σειρά', self.why(loses))
    # With a coach it is the board's to say something.
    self.assertNotIn('ήττες', self.why(loses, job(loses, coach)))
    self.assertIn('χωρίς προπονητή', self.why(user(2, rank=1, seen=recent)))
    self.assertIn('να παίξει 40 μέρες', self.why(user(3, rank=4, seen=long_ago)))
    self.assertIn('4 νίκες στη σειρά', self.why(user(4, rank=4, seen=recent, streak=4)))
    quiet = user(5, rank=4, seen=recent)
    self.assertIn('άδειο', self.why(quiet))
    self.assertIn('και για σένα', self.why(quiet, job(quiet, coach, 'press')))
    # In the Finals, unless somebody shouts for them already.
    self.assertIn('Πάει στα Finals', self.why(quiet, finalists={5}))
    self.assertIn('Πάει στα Finals', self.why(quiet, job(quiet, coach, 'press'), finalists={5}))
    self.assertNotIn('Finals', self.why(quiet, job(quiet, coach), finalists={5}))
    self.assertNotIn('Finals', self.why(quiet, finalists={6}))

  def test_an_empty_bench_is_for_the_coaches_alone(self):
    """An agent or a press officer has other reasons."""
    recent, coach = TODAY - timedelta(3), user(9, clubs=(), outsider=True)
    loses = user(1, rank=4, seen=recent, streak=-3)
    for one in (loses, user(2, rank=1, seen=recent), user(3, rank=4, seen=recent)):
      self.assertNotIn('προπονητή', self.why(one, for_coach=False, finalists={1, 2, 3}))
    text = '3 ήττες στη σειρά. Κάποιος πρέπει να τις εξηγήσει στον τύπο.'
    self.assertEqual(self.why(loses, for_coach=False), text)
    self.assertEqual(self.why(loses, job(loses, coach), for_coach=False), text)
    # And whoever loses is still the first one.
    ideas = scout.for_worker([user(3, rank=1, seen=recent), loses], [], TODAY, for_coach=False)
    self.assertEqual(ideas[0].who, loses)

  def test_everybody_is_there_and_the_ones_in_need_first(self):
    seen = TODAY - timedelta(3)
    fine = [user(number, rank=number, seen=seen) for number in range(2, 9)]
    loses = user(20, rank=9, seen=seen, streak=-5)
    ideas = scout.for_worker([*fine, loses], [], TODAY)
    self.assertEqual(ideas[0].who, loses)
    self.assertEqual({idea.who.key for idea in ideas}, {db.key for db in [*fine, loses]})


class WordsTest(unittest.TestCase):
  def test_every_reason_is_in_every_language(self):
    with open(os.path.join(MAIN, 'scout.py'), encoding='utf-8') as source:
      code = source.read()
    texts = [text for text in i18n.EN if "'%s'" % text in code]
    self.assertGreaterEqual(len(texts), 18)
    for text in texts:
      for words in i18n.WORDS.values():
        self.assertIn(text, words)


if __name__ == '__main__':
  unittest.main()
