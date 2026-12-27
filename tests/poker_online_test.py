"""The name a Poker member plays with online: one site, one name."""

import os
import sys
import types
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'main'))

import i18n  # noqa: E402
import poker_online  # noqa: E402


def member(site='', username='', clubs=('poker',)):
  return types.SimpleNamespace(
    poker_site=site, poker_username=username, club_tags_keys=lambda: list(clubs)
  )


class PokerOnlineTest(unittest.TestCase):
  def test_a_name_stays_as_they_typed_it(self):
    for typed, kept in (
      ('TheOne', 'TheOne'),
      ('  Mr  Anderson\n', 'Mr Anderson'),
      (' ', ''),
      (None, ''),
    ):
      self.assertEqual(poker_online.username_filter(typed), kept)

  def test_what_is_no_name(self):
    for username in ('Neo', 'Mr. Anderson_99', '$The€One$', 'Νίο', 'neo@matrix', 'x' * 40):
      self.assertIsNone(poker_online.problem(username), username)
    for username in ('x' * 41, 'neo\u200bneo', 'neo\x00', 'neo@example.com'):
      self.assertIn(poker_online.problem(username), i18n.EN, username)

  def test_one_site_and_one_name(self):
    for before, said, after in (
      (('', ''), ('pokerstars', 'Neo'), ('pokerstars', 'Neo')),
      # The other site takes its place.
      (('pokerstars', 'Neo'), ('ggpoker', 'Mr Anderson'), ('ggpoker', 'Mr Anderson')),
      # Emptied, or said out loud: nowhere.
      (('pokerstars', 'Neo'), ('pokerstars', ''), ('none', '')),
      (('pokerstars', 'Neo'), ('none', ''), ('none', '')),
      (('', ''), ('none', ''), ('none', '')),
      # Nothing said: as it was.
      (('', ''), ('', ''), ('', '')),
      (('', ''), ('ggpoker', ''), ('', '')),
      (('none', ''), ('none', ''), ('none', '')),
      (('pokerstars', 'Neo'), ('partypoker', 'Neo'), ('pokerstars', 'Neo')),
      # They took it up.
      (('none', ''), ('ggpoker', 'Neo'), ('ggpoker', 'Neo')),
    ):
      with self.subTest(before=before, said=said):
        self.assertEqual(poker_online.answer(member(*before), *said), after)

  def test_it_asks_the_club_until_they_answer(self):
    self.assertTrue(poker_online.asks(member()))
    self.assertFalse(poker_online.asks(member('pokerstars', 'Neo')))
    self.assertFalse(poker_online.asks(member('none')))
    self.assertFalse(poker_online.asks(member(clubs=['tennis'])))
    self.assertFalse(poker_online.asks(None))

  def test_the_names_by_site(self):
    neo, trinity = member('ggpoker', 'Neo'), member('pokerstars', 'Trinity')
    tank, cypher = member('ggpoker', 'Tank'), member('none')
    rows = poker_online.by_site([neo, cypher, trinity, tank, member()])
    self.assertEqual(
      [(name, members) for _, _, name, members in rows],
      [('PokerStars', [trinity]), ('GGPoker', [neo, tank])],
    )
    # A site that nobody plays on isn't there.
    self.assertEqual([row[0] for row in poker_online.by_site([neo])], ['ggpoker'])
    self.assertEqual(poker_online.by_site([cypher]), [])

  def test_the_name_of_a_site(self):
    self.assertEqual(poker_online.site_name('ggpoker'), 'GGPoker')
    self.assertEqual(poker_online.site_name('none'), '')


if __name__ == '__main__':
  unittest.main()
