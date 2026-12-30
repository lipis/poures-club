"""Tests for the stories in the paper of the Poker club (poker_news.py):

python tests/poker_news_test.py
"""

from datetime import datetime
from datetime import timedelta
import os
import string
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'main'))

from poker_stats_test import night  # noqa: E402

import i18n  # noqa: E402
import poker  # noqa: E402
import poker_news as news  # noqa: E402

START = datetime(2027, 1, 1, 23)


def at(minutes):
  return (START + timedelta(minutes=minutes)).strftime(poker.TIME_FORMAT)


def played(taps, kind='freezeout', number=1, special='', forgotten=False, **clock):
  """A night that is over. taps: 'minute who what', one after the other. What they did is one
  of in, top and out for cash, one of in, rebuy, addon and bust for a tournament; auto is the
  site showing somebody out, when everybody forgot about it."""
  actions = []
  for minute, who, what in (tap.split() for tap in taps):
    action = {'kind': {'auto': 'out'}.get(what, what), 'player': who, 'cents': 0}
    action |= {'auto': True} if what == 'auto' else {}
    action |= {'cents': 2000, 'times': 1} if what in ('in', 'top', 'rebuy', 'addon') else {}
    actions.append((minute, action))
  who = list(dict.fromkeys(action['player'] for _minute, action in actions))
  night_db = night(number, kind, who, [action for _minute, action in actions])
  for (minute, _action), action in zip(actions, night_db.actions):
    action['at'] = at(int(minute))
  night_db.special, night_db.forgotten, night_db.setup = special, forgotten, None
  night_db.seconds, night_db.clock = 5 * 3600 + 12 * 60, dict(clock) or None
  return night_db


def told(night_db, **more):
  """What happened as [(minute, what, who)], with the place after whoever has one."""
  return [
    (
      round((moment.at - START).total_seconds() / 60),
      moment.kind,
      ' '.join(moment.who) + (' #%d' % moment.place if moment.place else ''),
    )
    for moment in news.tell(night_db, **more).moments
  ]


CASH = (
  '0 u1 in', '4 u2 in', '9 g1 in', '31 u3 in', '38 u4 in', '64 u5 in', '75 u2 top', '80 u4 top',
  '165 u3 top', '172 u2 out', '224 g1 out', '231 u4 out', '250 u4 in', '308 u5 out', '309 u4 out',
  '312 u3 out', '314 u1 out',
)  # fmt: skip
TOURNAMENT = (
  '0 u1 in', '1 u2 in', '2 u3 in', '3 u4 in', '40 u5 in', '60 u4 bust', '62 u4 rebuy',
  '70 u1 addon', '90 u5 bust', '120 u4 bust', '121 u3 bust', '141 u2 bust',
)  # fmt: skip


class MomentsTest(unittest.TestCase):
  def test_a_night_of_cash(self):
    self.assertEqual(
      told(played(CASH, 'cash', special='new-year')),
      [
        (0, 'open', 'u1 u2 g1'),
        (31, 'in', 'u3 u4'),
        (64, 'in', 'u5'),
        (75, 'more', 'u2 u4'),
        (165, 'more', 'u3'),
        (172, 'out', 'u2'),
        (224, 'out', 'g1 u4'),
        (250, 'back', 'u4'),
        (314, 'end', 'u5 u4 u3 u1'),
      ],
    )

  def test_a_tournament(self):
    night_db = played(TOURNAMENT, 'rebuy', began=at(10))
    self.assertEqual(
      told(night_db),
      [
        # The door shuts when the clock starts, with everybody who was there by then.
        (10, 'open', 'u1 u2 u3 u4'),
        (40, 'in', 'u5'),
        (60, 'gone', 'u4'),
        (62, 'back', 'u4'),
        (90, 'bust', 'u5 #5'),
        (120, 'bust', 'u4 #4'),
        (121, 'bust', 'u3 #3'),
        (121, 'duel', 'u1 u2'),
        (141, 'bust', 'u2 #2'),
        (141, 'win', 'u1'),
      ],
    )
    story = news.tell(night_db)
    self.assertEqual((story.star, story.duel, story.late), (['u1'], 20 * 60, 1))
    self.assertEqual([place for place, _ids in story.standing], [1, 2, 3, 4, 5])

  def test_what_was_taken_back_never_happened(self):
    night_db = played((*TOURNAMENT[:4], '20 u2 bust', '30 u4 bust', '40 u3 bust', '50 u2 bust'))
    night_db.actions[4]['undone'] = True
    self.assertEqual(told(night_db)[1], (30, 'bust', 'u4 #4'))

  def test_they_share_it(self):
    night_db = played(('0 u1 in', '1 u2 in', '2 u3 in', '50 u3 bust'), dealt=at(70))
    night_db.deal = {'u1': 3000, 'u2': 3000}
    self.assertEqual(told(night_db)[-1], (70, 'deal', 'u1 u2'))
    self.assertEqual(news.tell(night_db).kind, 'deal')

  def test_nobody_remembers_the_end(self):
    taps = ('0 u1 in', '1 u2 in', '2 u3 in', '50 u3 out', '300 u1 auto', '300 u2 auto')
    self.assertEqual(told(played(taps, 'cash'))[-1], (300, 'lost', ''))
    # Of a tournament that several still played in there is no winner either.
    night_db = played(('0 u1 in', '1 u2 in', '2 u3 in', '50 u3 bust'), forgotten=True)
    night_db.deal, night_db.clock = {'u1': 3000, 'u2': 3000}, {'dealt': at(90)}
    self.assertEqual(told(night_db)[-1], (90, 'lost', ''))
    self.assertEqual((news.tell(night_db).kind, news.tell(night_db).star), ('lost', []))


class StoryTest(unittest.TestCase):
  def test_which_nights_are_big(self):
    self.assertTrue(news.is_big(played(TOURNAMENT)))
    self.assertTrue(news.is_big(played(CASH, 'cash', special='new-year')))
    self.assertFalse(news.is_big(played(CASH, 'cash')))
    self.assertFalse(news.is_big(played(())))  # nobody came

  def test_what_kind_of_a_night(self):
    kind = lambda night_db, **more: news.tell(night_db, **more).kind
    night_db = played(TOURNAMENT)
    self.assertEqual(kind(night_db), 'plain')
    self.assertEqual(kind(night_db, before=['u2']), 'plain')
    self.assertEqual(kind(night_db, before=['u1']), 'again')
    self.assertEqual(kind(played(CASH, 'cash', special='new-year')), 'reunion')
    # Everybody else at the table had more.
    elo = {'u1': 1450, 'u2': 1500, 'u3': 1510, 'u4': 1550, 'u5': 1500}
    self.assertEqual(kind(night_db, elo=elo), 'surprise')
    self.assertEqual(kind(night_db, elo=elo | {'u5': 1450}), 'plain')
    self.assertEqual(kind(night_db, elo={'u1': 1450, 'u2': 1500}), 'plain')  # hardly anybody

  def test_a_guest_never_wins_twice(self):
    taps = ('0 g1 in', '1 u2 in', '2 u3 in', '50 u2 bust', '60 u3 bust')
    self.assertEqual(news.tell(played(taps), before=['g1']).kind, 'plain')

  def test_outside_nobody_hears_who_asked_for_more(self):
    kinds = lambda story: [moment.kind for moment in story.moments]
    cash = news.tell(played(CASH, 'cash', special='new-year'))
    self.assertEqual(kinds(news.outside(cash)), [one for one in kinds(cash) if one != 'more'])
    self.assertIn('back', kinds(news.outside(cash)))
    rebuys = news.outside(news.tell(played(TOURNAMENT, 'rebuy')))
    self.assertFalse({'more', 'gone', 'back'} & set(kinds(rebuys)))
    self.assertEqual(kinds(rebuys)[-1], 'win')

  def test_it_reads_the_same_every_time(self):
    texts = lambda number: [
      news.head(news.tell(played(TOURNAMENT, number=number))),
      *(both for _moment, both in news.lines(news.tell(played(TOURNAMENT, number=number)))),
    ]
    self.assertEqual(texts(7), texts(7))
    self.assertGreater(len({str(texts(number)) for number in range(1, 9)}), 2)
    # The same thing twice in a night is told in other words.
    said = [both for moment, both in news.lines(news.tell(played(TOURNAMENT))) if moment.place]
    self.assertEqual(len(said), len(set(said)))


class WordsTest(unittest.TestCase):
  def test_every_text_is_there_in_every_language(self):
    texts = [text for kinds in news.LINES.values() for both in kinds for text in both]
    texts += [text for some in news.HEADS.values() for text in some]
    texts += [*news.LEADS.values(), news.LEAD, *news.QUOTES]
    texts += [news.PUB_HEAD, news.PUB_LEAD, *news.PUB_TEXT]
    names = lambda text: sorted(name for _, name, _, _ in string.Formatter().parse(text) if name)
    for lang, there in i18n.WORDS.items():
      for text in texts:
        self.assertIn(text, there, lang)
        said = i18n.FORMS.sub('', there[text])
        self.assertEqual(names(said), names(text), (lang, text))
        self.assertNotRegex(there[text], '[α-ωά-ώ]', lang)
        self.assertNotIn('€', text + there[text])

  def test_there_are_words_for_all_of_it(self):
    self.assertEqual(set(news.LEADS) - set(news.HEADS), set())
    seen = {'gone', 'back', 'lost', 'deal'}
    for night_db in (played(CASH, 'cash'), played(TOURNAMENT, 'rebuy')):
      seen |= {moment.kind for moment in news.tell(night_db).moments}
    self.assertEqual(seen, set(news.LINES))


if __name__ == '__main__':
  unittest.main()
