"""How the name of whoever signs up is written (main/greek_spelling.py)."""

import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'main'))

import greek_spelling  # noqa: E402

# Wherever they are.
GREEK = {
  'Giorgos Papadopoulos': 'Γιώργος Παπαδόπουλος',
  'giwrgos papadopoulos': 'Γιώργος Παπαδόπουλος',
  'ΓΙΩΡΓΟΣ ΠΑΠΑΔΟΠΟΥΛΟΣ': 'Γιώργος Παπαδόπουλος',
  'γιώργος παπαδόπουλος': 'Γιώργος Παπαδόπουλος',
  'Γιώργος  Παπαδόπουλος': 'Γιώργος Παπαδόπουλος',
  'Νίκος Papadimitriou': 'Νίκος Παπαδημητρίου',
  'Dhmhtrhs Papadakhs': 'Δημήτρης Παπαδάκης',
  'Xristos Patatidis': 'Χρήστος Πατατίδης',
  'Babis Patatakis': 'Μπάμπης Πατατάκης',
  'Maria Papadopoulou': 'Μαρία Παπαδοπούλου',
  'Anna-Maria Nikolaidou': 'Άννα-Μαρία Νικολαΐδου',
  'Papadakis Nikos': 'Παπαδάκης Νίκος',
  'Yannis Markou': 'Γιάννης Μάρκου',
}
# The same letters, and it takes Greece or Cyprus to be sure.
AT_HOME = {
  'George Papadakis': 'Γιώργος Παπαδάκης',
  'Nikos': 'Νίκος',
  'Nikos P.': 'Νίκος Π.',
  'Maria Markou': 'Μαρία Μάρκου',
}
# Nobody touches these, in Greece either.
OTHERS = [
  'John Smith',
  'Maria Rossi',
  'Anna Ivanova',
  'Marcos Santos',
  'Chris Harris',
  'Sofia Lind',
  'José García',
  'Ronan McPotato',
  'Lars van der Berg',
  'Ζήκο Falta',
  'J. R. Potato',
  'Сергей Иванов',
  'google_user_12',
  '🥔',
  '',
]


class GreekSpellingTest(unittest.TestCase):
  def written(self, names, country):
    return {name: greek_spelling.proper(name, country) for name in names}

  def test_greek_names(self):
    for country in ('GR', 'DK', None):
      self.assertEqual(self.written(GREEK, country), GREEK)

  def test_where_they_sign_up_from(self):
    for country in ('GR', 'CY'):
      self.assertEqual(self.written(AT_HOME, country), AT_HOME)
    for country in ('US', 'ZZ', None):
      self.assertEqual(self.written(AT_HOME, country), {name: name for name in AT_HOME})

  def test_names_from_elsewhere(self):
    for country in ('GR', 'DK', None):
      self.assertEqual(self.written(OTHERS, country), {name: name for name in OTHERS})
    self.assertEqual(greek_spelling.proper('JOHN SMITH'), 'John Smith')
    self.assertEqual(greek_spelling.proper('lars van der berg'), 'Lars van der Berg')

  def test_what_is_right_already_stays(self):
    for name in (*GREEK.values(), *AT_HOME.values()):
      self.assertEqual(greek_spelling.proper(name, 'GR'), name)

  def test_first_name(self):
    first = greek_spelling.first_name
    self.assertEqual(first('Γιώργος Παπαδόπουλος'), 'Γιώργος')
    self.assertEqual(first('Παπαδάκης Νίκος'), 'Νίκος')
    self.assertEqual(first('Potato Lars', 'Lars'), 'Lars')
    self.assertEqual(first('J. R. Potato'), 'J. R. Potato')
    self.assertEqual(first('Lars'), 'Lars')


if __name__ == '__main__':
  unittest.main()
