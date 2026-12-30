import os
import sys
import threading
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'main'))

from once import asking_once
from once import once

asked = []


@once
def players(club='tennis'):
  asked.append(club)
  return ['alice', 'bob', len(asked)]


@once
def nobody():
  asked.append('nobody')


@once
def broken():
  asked.append('broken')
  raise LookupError


class OnceTest(unittest.TestCase):
  def setUp(self):
    asked.clear()

  def test_only_within_asking_once(self):
    self.assertEqual((players(), players()), (['alice', 'bob', 1], ['alice', 'bob', 2]))
    with asking_once():
      self.assertEqual((players(), players()), (['alice', 'bob', 3],) * 2)
    # What was true then is forgotten.
    self.assertEqual(players()[-1], 4)
    with asking_once():
      self.assertEqual(players()[-1], 5)

  def test_another_question_has_another_answer(self):
    with asking_once():
      for _ in range(2):
        players(), players('chess'), players(club='poker'), nobody()
    self.assertEqual(asked, ['tennis', 'chess', 'poker', 'nobody'])

  def test_everybody_gets_a_list_of_their_own(self):
    with asking_once():
      mine = players()
      mine.reverse()
      mine.clear()
      self.assertEqual(players(), ['alice', 'bob', 1])

  def test_one_inside_another(self):
    with asking_once():
      players()
      with asking_once():
        players()
      players()
    self.assertEqual(asked, ['tennis'])

  def test_it_ends_however_it_ends(self):
    with self.assertRaises(ZeroDivisionError), asking_once():
      players()
      raise ZeroDivisionError
    players()
    self.assertEqual(asked, ['tennis'] * 2)

  def test_no_answer_is_asked_again(self):
    with asking_once():
      for _ in range(2):
        self.assertRaises(LookupError, broken)
    self.assertEqual(asked, ['broken'] * 2)

  def test_two_pages_at_the_same_time_know_nothing_of_each_other(self):
    with asking_once():
      players()
      other = threading.Thread(target=players)
      other.start()
      other.join()
    self.assertEqual(asked, ['tennis'] * 2)

  def test_around_a_function(self):
    @asking_once()
    def page():
      return players() == players()

    self.assertTrue(page())
    self.assertTrue(page())
    self.assertEqual(asked, ['tennis'] * 2)


if __name__ == '__main__':
  unittest.main()
