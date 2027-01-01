"""The search of the lists finds a name however it is written
(main/static/src/script/site/greeklish.ts). It needs node and `pnpm install`, as the site does."""

import json
import os
import shutil
import subprocess
import unittest

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..')
# Each line is one name, and any of them finds all the others.
SAME = [
  'Γιώργος Giorgos Yiorgos Yorgos giwrgos gewrgos ΓΙΩΡΓΟΣ γιωργος',
  'Δημήτρης Dimitris Dhmhtrhs Dimitrhs dimhtris',
  'Χρήστος Christos Xristos Hristos Xrhstos',
  'Μπάμπης Mpampis Babis Bampis',
  'Κωνσταντίνος Konstantinos Constantinos Konstadinos kwnstantinos',
  'Θανάσης Thanasis 8anasis Thanashs',
  'Σταύρος Stavros Stauros Stayros',
  'Λευτέρης Lefteris Leuterhs Leyteris',
  'Άγγελος Angelos Aggelos',
  'Παναγιώτης Panagiotis Panayiotis Panagiwths',
  'Κουτσός Koutsos Kutsos',
  'Κυριάκος Kyriakos Kiriakos Kuriakos',
  'Ξένια Xenia Ksenia 3enia',
  'Μιχάλης Michalis Mixalis Mihalis Mixalhs',
  'Ψάλτης Psaltis psalths',
  'Νίκη Niki Nikh Nikki',
  'Φώτης Fotis Photis fwths',
  'Сергей sergey',
]


@unittest.skipUnless(shutil.which('node'), 'needs node')
class GreeklishTest(unittest.TestCase):
  def found(self, asked):
    done = subprocess.run(
      ['node', os.path.join(ROOT, 'tests', 'greeklish.js'), json.dumps(asked)],
      capture_output=True,
      cwd=ROOT,
      text=True,
      timeout=60,
    )
    self.assertEqual(done.returncode, 0, done.stderr)
    return [one for one, is_in in zip(asked, json.loads(done.stdout)) if is_in]

  def test_any_way_finds_any_other(self):
    asked = [[a, b] for line in SAME for a in line.split() for b in line.split()]
    found = self.found(asked)
    self.assertEqual([one for one in asked if one not in found], [])

  def test_the_start_is_enough(self):
    asked = [
      ['Γιώργος', 'geo'],
      ['Γεωργόπουλος', 'geo'],
      ['George', 'geo'],
      ['George', 'γεω'],
      ['Papadopoulos', 'παπαδ'],
    ]
    for name, typed in [
      ('Κωνσταντίνος', 'konstantinos'),
      ('Κωνσταντίνος', 'constantinos'),
      ('Μπάμπης', 'mpampis'),
      ('Κουτσός', 'koutsos'),
      ('Χρήστος', 'xristos'),
      ('Θανάσης', 'thanasis'),
      ('Konstantinos', 'κωνσταντίνος'),
    ]:
      asked += [[name, typed[:n]] for n in range(3, len(typed) + 1)]
    found = self.found(asked)
    self.assertEqual([one for one in asked if one not in found], [])

  def test_others_stay_out(self):
    asked = [
      ['Νίκος nikos@gmail.com', 'maria'],
      ['Νίκος nikos@gmail.com', 'mel'],  # Μελέτης, and not every gmail
      ['Νίκος nikos@gmail.com', 'γιωργος'],
      ['Ελένη', 'giorgos'],
      ['Νίκος +306900000078', '778'],
      ['Νίκος', '@'],
    ]
    self.assertEqual(self.found(asked), [])
    asked = [['Νίκος nikos@gmail.com', 'gmail'], ['Νίκος +306900000078', '0078']]
    self.assertEqual(self.found(asked), asked)


if __name__ == '__main__':
  unittest.main()
