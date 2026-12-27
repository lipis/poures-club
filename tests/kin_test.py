"""What everyone in the family is to everyone else (main/kin.py)."""

from collections import namedtuple
import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'main'))

import i18n
import kin

One = namedtuple('One', 'id relation parent spouse')


def family(**people):
  """{name: One}, from name='relation' or name=('relation', 'their parent or spouse')."""
  found = {'keeper': One('keeper', kin.KEEPER, None, None)}
  for name, what in people.items():
    key, parent = what if isinstance(what, tuple) else (what, None)
    found[name] = One(name, kin.BY_KEY[key], parent, parent)
  return found


class KinTest(unittest.TestCase):
  def check(self, people, viewer, expected):
    for name, relation in expected.items():
      seen = kin.seen_by(people[viewer], people[name], people.values())
      self.assertEqual(seen, relation, (viewer, name))

  def test_every_name_has_its_english(self):
    self.assertEqual([name for name in kin.NAMES.values() if name not in i18n.EN], [])

  def test_what_is_worked_out_has_a_name(self):
    for kind in [*kin.ALWAYS.values(), *kin.UP.values(), *kin.DOWN.values()]:
      for sex in 'fm':
        self.assertIn((kind, sex), kin.NAMES)

  def test_the_keeper_sees_what_was_picked(self):
    people = family(mum='mother', kid=('nephew', 'sis'), sis='sister')
    self.check(people, 'keeper', {'mum': 'Μαμά', 'kid': 'Ανιψιός', 'sis': 'Αδερφή'})
    self.check(people, 'keeper', {'keeper': None})

  def test_each_side(self):
    people = family(
      mum='mother',
      dad='father',
      gran='grandmother',
      sis='sister',
      bro='brother',
      wife='wife',
      inlaw='mother-in-law',
      son=('son', 'wife'),
      girl='daughter',
      niece=('niece', 'sis'),
      nephew=('nephew', 'sis'),
      cousin=('niece', 'bro'),
      stray='niece',
    )
    self.check(
      people,
      'mum',
      {
        'keeper': 'Γιος',
        'sis': 'Κόρη',
        'wife': 'Νύφη',
        'son': 'Εγγονός',
        'niece': 'Εγγονή',
        # Not certain: his other side, a couple that may not be one any more.
        'dad': None,
        'gran': None,
        'stray': None,
      },
    )
    self.check(
      people,
      'sis',
      {
        'keeper': 'Αδερφός',
        'bro': 'Αδερφός',
        'mum': 'Μαμά',
        'gran': 'Γιαγιά',
        'son': 'Ανιψιός',
        'niece': 'Κόρη',
        'nephew': 'Γιος',
        'cousin': 'Ανιψιά',
        'stray': None,
      },
    )
    self.check(
      people,
      'niece',
      {
        'keeper': 'Θείος',
        'sis': 'Μαμά',
        'bro': 'Θείος',
        'mum': 'Γιαγιά',
        'gran': 'Προγιαγιά',
        'nephew': 'Αδερφός',
        'cousin': 'Ξαδέρφη',
        'son': 'Ξάδερφος',
        'stray': None,
      },
    )
    self.check(
      people,
      'son',
      {
        'keeper': 'Μπαμπάς',
        'wife': 'Μαμά',
        'inlaw': 'Γιαγιά',
        'girl': 'Αδερφή',
        'sis': 'Θεία',
        'dad': 'Παππούς',
        'gran': 'Προγιαγιά',
        'niece': 'Ξαδέρφη',
      },
    )
    # Nobody said whose the girl is, on the other side.
    self.check(people, 'girl', {'keeper': 'Μπαμπάς', 'wife': None, 'inlaw': None})
    self.check(people, 'wife', {'keeper': 'Άντρας', 'son': 'Γιος', 'girl': None, 'inlaw': 'Μαμά'})
    self.check(people, 'inlaw', {'keeper': 'Γαμπρός', 'wife': 'Κόρη', 'son': 'Εγγονός'})
    self.check(people, 'gran', {'keeper': 'Εγγονός', 'son': 'Δισέγγονος', 'niece': 'Δισέγγονη'})

  def test_a_sibling_and_their_husband(self):
    people = family(
      mum='mother',
      gran='grandmother',
      sis='sister',
      husband='sister-husband',
      bro='brother',
      niece=('niece', 'sis'),
      nephew=('nephew', 'husband'),
      cousin=('niece', 'bro'),
      stray='niece',
      son='son',
    )
    self.check(people, 'keeper', {'husband': 'Άντρας αδερφής'})
    self.check(
      people,
      'husband',
      {
        'keeper': 'Κουνιάδος',
        'sis': 'Γυναίκα',
        'bro': 'Κουνιάδος',
        'mum': 'Πεθερά',
        'niece': 'Κόρη',
        'nephew': 'Γιος',
        'cousin': 'Ανιψιά',
        'son': 'Ανιψιός',
        'stray': None,
        'gran': None,
      },
    )
    for viewer, relation in (
      ('sis', 'Άντρας'),
      ('mum', 'Γαμπρός'),
      ('bro', 'Άντρας αδερφής'),
      ('niece', 'Μπαμπάς'),
      ('nephew', 'Μπαμπάς'),
      ('cousin', 'Θείος'),
      ('son', 'Θείος'),
      ('stray', None),
    ):
      self.check(people, viewer, {'husband': relation})
    self.check(people, 'sis', {'nephew': 'Γιος'})
    self.check(people, 'niece', {'nephew': 'Αδερφός'})
    self.check(people, 'mum', {'nephew': 'Εγγονός'})

  def test_with_two_sisters_somebody_has_to_say(self):
    people = family(one='sister', two='sister', husband='sister-husband')
    self.check(people, 'one', {'husband': None})
    self.check(people, 'husband', {'one': None, 'keeper': 'Κουνιάδος'})
    people = family(one='sister', two='sister', husband=('sister-husband', 'two'))
    self.check(people, 'one', {'husband': 'Άντρας αδερφής'})
    self.check(people, 'two', {'husband': 'Άντρας'})
    self.check(people, 'husband', {'one': 'Κουνιάδα', 'two': 'Γυναίκα'})

  def test_a_parent_who_is_gone(self):
    people = family(mum='mother', kid=('niece', 'nobody'))
    self.check(people, 'kid', {'keeper': 'Θείος', 'mum': None})


if __name__ == '__main__':
  unittest.main()
