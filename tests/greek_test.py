"""Greek names (main/greek.py)."""

import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'main'))

import greek  # noqa: E402

# How they are written, and how somebody shouts them across the street.
CALLED = {
  'Νίκος': 'Νίκο',
  'Γιώργος': 'Γιώργο',
  'Πέτρος': 'Πέτρο',
  'Σταύρος': 'Σταύρο',
  'Αλέκος': 'Αλέκο',
  'Κυριάκος': 'Κυριάκο',
  'Στέλιος': 'Στέλιο',
  'Κώστας': 'Κώστα',
  'Λουκάς': 'Λουκά',
  'Οδυσσέας': 'Οδυσσέα',
  'Γιάννης': 'Γιάννη',
  'Περικλής': 'Περικλή',
  'Σταυράκης': 'Σταυράκη',
  'Άκις': 'Άκι',
  'Παππούς': 'Παππού',
  'Αλέξανδρος': 'Αλέξανδρε',
  'Στέφανος': 'Στέφανε',
  'Μάριος': 'Μάριε',
  'Δημήτριος': 'Δημήτριε',
  'Κωνσταντίνος': 'Κωνσταντίνε',
  'Γιατρός': 'Γιατρέ',
  # In a hurry, without the accents.
  'Νικος': 'Νικο',
  'Γιωργος': 'Γιωργο',
  'Κυριακος': 'Κυριακο',
  'Αλεξανδρος': 'Αλεξανδρε',
  # Nothing changes in these.
  'Ελένη': 'Ελένη',
  'Φρόσω': 'Φρόσω',
  'Μιχαήλ': 'Μιχαήλ',
  'Nikos': 'Nikos',
  '': '',
}


class GreekTest(unittest.TestCase):
  def test_how_we_call_somebody(self):
    self.assertEqual({name: greek.vocative(name) for name in CALLED}, CALLED)


if __name__ == '__main__':
  unittest.main()
