"""The groups of the Bulldogs with a night of their own (packs.py): their days, how regular
everybody is, and the votes. The pages are in app_test.py."""

from datetime import date
from datetime import datetime
from datetime import time
from datetime import timedelta
import os
import sys
import unittest

# config reads this once, when it is first imported: see tests/app_test.py.
os.environ['POURES_TESTING'] = '1'
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'main'))

from google.appengine.ext import ndb  # noqa: E402

import bulldogs  # noqa: E402
import model  # noqa: E402
import packs  # noqa: E402

THURSDAY = date(2027, 1, 7)
NOW = datetime(2027, 1, 7, 16)
WEEK = timedelta(days=7)
A, B, C, D = (ndb.Key(model.User, number) for number in range(1, 5))


def user(key):
  return model.User(key=key, name=str(key.id()), nickname=str(key.id()))


class Paper(bulldogs.Book):
  """The book with one group in it, and no datastore."""

  def __init__(self, *keys, **more):
    values = dict(name='The pack', weekday=3, at=time(21), user_key=A, **more)
    self.only = model.Pack(
      id=1, crew_keys=list(keys), crew_since=[THURSDAY - 10 * WEEK] * len(keys), **values
    )

  def pack(self, pack_id):
    return self.only if pack_id == 1 else None

  def put_pack(self, pack_db):
    self.only = pack_db

  def write(self, fn):
    return fn()


class NightsTest(unittest.TestCase):
  def test_the_next_one(self):
    pack_db = Paper(A).only
    for days, hour, ahead in ((0, 16, 0), (0, 26, 0), (1, 10, 6), (-1, 10, 1)):
      now = datetime(2027, 1, 7) + timedelta(days=days, hours=hour)
      self.assertEqual(packs.next_day(pack_db, now), bulldogs.tonight(now) + timedelta(days=ahead))

  def test_who_hears(self):
    pack_db = Paper(A, B).only
    hears = lambda why, keys: packs.who_hears(
      model.Evening(key=bulldogs.key_of(THURSDAY), why=why, pack_keys=keys), [pack_db]
    )
    self.assertEqual(hears('The pack', [pack_db.key]), {A, B})
    # A birthday, or anything else that somebody has written, is for all of us.
    self.assertIsNone(hears('', [pack_db.key]))
    self.assertIsNone(hears('We won', [pack_db.key]))
    self.assertIsNone(hears('The pack', []))


class EloTest(unittest.TestCase):
  def nights(self, *there):
    return [(THURSDAY + n * WEEK, {*keys}) for n, keys in enumerate(there)]

  def scores(self, *there, since=None):
    return packs.scores(self.nights(*there), since or dict.fromkeys((A, B, C), THURSDAY))

  def test_whoever_comes_goes_up(self):
    self.assertEqual(self.scores(), {A: 1500, B: 1500, C: 1500})
    self.assertEqual(self.scores((A,)), {A: 1516, B: 1492, C: 1492})
    self.assertEqual(self.scores((A, B)), {A: 1508, B: 1508, C: 1484})
    found = self.scores(*[(A, B), (A,)] * 10)
    self.assertTrue(found[A] > found[B] > found[C])
    self.assertAlmostEqual(sum(found.values()), 4500, delta=2)

  def test_all_of_us_or_nobody_is_no_game(self):
    self.assertEqual(self.scores((A, B, C), (), (D,)), {A: 1500, B: 1500, C: 1500})
    self.assertEqual(self.scores((A,), since={A: THURSDAY}), {A: 1500})

  def test_nobody_loses_a_night_from_before_they_signed_up(self):
    since = {A: THURSDAY, B: THURSDAY, C: THURSDAY + WEEK}
    self.assertEqual(self.scores((A,), since=since), {A: 1516, B: 1484, C: 1500})
    self.assertLess(self.scores((A,), (A,), since=since)[C], 1500)

  def test_of_a_group_and_overall(self):
    pack_db = Paper(A, B, C).only
    page = lambda day, *keys, food=False, **more: model.Evening(
      key=bulldogs.key_of(day, food), going_keys=list(keys), starts_at=NOW, **more
    )
    older = [
      page(THURSDAY - timedelta(days=1), B),
      page(THURSDAY - WEEK, A, B, pack_keys=[pack_db.key]),
      page(THURSDAY - WEEK, C, food=True),
    ]
    members = [user(key) for key in (A, B, C)]
    found = packs.in_pack(pack_db, older, members)
    self.assertEqual(found, {A: 1508, B: 1508, C: 1484})
    self.assertEqual(packs.overall(older, members), {A: 1484, B: 1516})
    self.assertEqual(set(packs.in_pack(pack_db, older, members[:2])), {A, B})


class VoteTest(unittest.TestCase):
  ELO = {A: 1600, B: 1500, C: 1450, D: 1400}
  NEW = {'name': 'The pack', 'weekday': 4, 'at': time(20, 30)}

  def suggest(self, *keys, by=A, elo=None):
    self.book = Paper(*keys)
    self.elo = elo or {key: self.ELO[key] for key in keys}
    return packs.suggest(self.book, 1, user(by), NOW, self.NEW, self.elo)[1]

  def vote(self, key, yes, now=NOW, about=None):
    about = about or packs.stamp(self.book.only)
    return packs.vote(self.book, 1, user(key), now, yes, about, self.elo)[1]

  def test_alone_it_changes_at_once(self):
    self.assertEqual(self.suggest(A), {'weekday': 4, 'at': '20:30'})
    self.assertEqual((self.book.only.weekday, self.book.only.at), (4, time(20, 30)))
    self.assertIsNone(self.book.only.idea)

  def test_nothing_new_is_no_vote(self):
    book = Paper(A, B)
    same = {'name': 'The pack', 'weekday': 3, 'at': time(21)}
    self.assertIsNone(packs.suggest(book, 1, user(A), NOW, same, self.ELO)[1])
    self.assertIsNone(book.only.idea)
    packs.suggest(book, 1, user(C), NOW, self.NEW, self.ELO)  # not one of them
    self.assertIsNone(book.only.idea)

  def test_the_majority_changes_it(self):
    self.assertIsNone(self.suggest(A, B, C, D))
    self.assertEqual(self.book.only.weekday, 3)
    self.assertIsNone(self.vote(D, False))
    self.assertEqual(self.vote(B, True), {'weekday': 4, 'at': '20:30'})
    self.assertEqual(self.book.only.weekday, 4)

  def test_two_against_two_is_up_to_the_regulars(self):
    self.suggest(A, B, C, D)
    self.vote(B, False)
    self.assertIsNone(self.vote(C, False))
    self.assertTrue(self.book.only.idea)
    self.assertEqual(self.vote(D, True), {'weekday': 4, 'at': '20:30'})  # 3000 to 2950
    self.suggest(A, B, C, D, by=D)
    self.vote(C, True)
    self.vote(A, False)
    self.assertTrue(self.book.only.idea)  # 2850 to 1600, and B can still turn it
    self.assertIsNone(self.vote(B, False))
    self.assertIsNone(self.book.only.idea)

  def test_nobody_decides_on_the_spot(self):
    self.assertIsNone(self.suggest(A, B))
    self.assertTrue(self.book.only.idea)
    self.assertEqual(self.vote(B, False), {'weekday': 4, 'at': '20:30'})
    # With the same Elo it is a draw, and nothing changes.
    self.suggest(A, B, elo={A: 1500, B: 1500})
    self.assertIsNone(self.vote(B, False))
    self.assertIsNone(self.book.only.idea)

  def test_at_the_end_of_the_week(self):
    close = lambda after: packs.close(
      self.book, 1, packs.stamp(self.book.only), NOW + after, self.elo
    )[1]
    self.suggest(A, B, C, D)
    self.assertIsNone(close(packs.VOTE - timedelta(minutes=1)))
    self.assertEqual(close(packs.VOTE), {'weekday': 4, 'at': '20:30'})
    self.suggest(D, B, C, A, by=D)
    self.vote(B, False)
    self.assertIsNone(close(packs.VOTE))
    self.assertEqual((self.book.only.idea, self.book.only.weekday), (None, 3))

  def test_a_vote_can_change_and_an_idea_be_taken_back(self):
    self.suggest(A, B, C, D)
    old = packs.stamp(self.book.only)
    self.vote(D, False)
    self.vote(D, False)
    self.assertEqual(packs.count(self.book.only, self.elo)[:4], (1600, 1400, 5950, 2))
    self.assertEqual(self.book.only.no_keys, [D])
    self.vote(A, False)
    self.assertIsNone(self.book.only.idea)
    # A page from before that doesn't vote for the next one.
    packs.suggest(self.book, 1, user(B), NOW + timedelta(hours=1), self.NEW, self.elo)
    self.vote(C, False, about=old)
    self.assertEqual(self.book.only.no_keys, [])

  def test_leaving_takes_the_vote_along(self):
    self.suggest(A, B, C)
    self.vote(C, False)
    self.assertTrue(self.book.only.idea)
    self.elo.pop(C)
    packs.leave(self.book, 1, user(C), NOW, self.elo)
    self.assertEqual(self.book.only.crew_keys, [A, B])
    self.assertTrue(self.book.only.idea)
    self.elo.pop(B)
    found = packs.leave(self.book, 1, user(B), NOW, self.elo)[1]
    self.assertEqual(found, {'weekday': 4, 'at': '20:30'})
    packs.leave(self.book, 1, user(A), NOW, {})
    self.assertEqual(packs.alive([self.book.only]), [])
    packs.join(self.book, 1, user(D), NOW)
    self.assertEqual(packs.joined(self.book.only), {D: THURSDAY})


if __name__ == '__main__':
  unittest.main()
