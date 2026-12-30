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
    for kind in {kind for sees in kin.SEES.values() for kind in sees.values()} | set(kin.BACK):
      for sex in 'fm':
        self.assertIn((kind, sex), kin.NAMES)

  def test_the_table_has_no_strangers(self):
    everything = kin.known_as(family(one='wife')['one'], [])
    self.assertEqual(everything, ['wife', 'spouse'])
    kinds = {relation.kind for relation in kin.RELATIONS} | {'keeper'}
    exact = {
      'his parent',
      'the son',
      'his wife',
      'her sibling',
      'their child',
      'wife',
      'spouse of one here',
      'sibling of the wife',
      'sibling of the husband',
      'child of the couple',
      'child of one here',
      'child of a sibling',
      'child of an in-law',
    }
    for viewer, sees in kin.SEES.items():
      self.assertEqual({viewer, *sees} - kinds - exact, set())

  def test_everyone_sees_the_keeper_as_something(self):
    for relation in kin.RELATIONS:
      people = family(one=relation.key)
      seen = kin.seen_by(people['one'], people['keeper'], people.values())
      self.assertIn(seen, kin.NAMES.values(), relation.key)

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

  def test_two_husbands_and_one_sister(self):
    people = family(sis='sister', one='sister-husband', two='sister-husband')
    self.check(people, 'one', {'sis': None, 'two': None})
    # Once it is known whose the one is, there is nobody left for the other.
    people = family(sis='sister', one=('sister-husband', 'sis'), two='sister-husband')
    self.check(people, 'sis', {'one': 'Άντρας', 'two': None})
    self.check(people, 'one', {'two': None})
    people = family(
      sis='sister', sis2='sister', one=('sister-husband', 'sis'), two='sister-husband'
    )
    self.check(people, 'two', {'sis2': 'Γυναίκα', 'sis': 'Κουνιάδα'})

  def test_the_parents_of_a_husband(self):
    people = family(
      mum='mother',
      dad='father',
      sis='sister',
      husband='sister-husband',
      bro='brother',
      his_mum='sister-mother-in-law',
      his_dad='sister-father-in-law',
      niece=('niece', 'sis'),
      nephew=('nephew', 'husband'),
      cousin=('niece', 'bro'),
      stray='niece',
    )
    self.check(people, 'keeper', {'his_mum': 'Πεθερά αδερφής', 'his_dad': 'Πεθερός αδερφής'})
    self.check(
      people,
      'his_mum',
      {
        'keeper': 'Αδερφός νύφης',
        'bro': 'Αδερφός νύφης',
        'sis': 'Νύφη',
        'husband': 'Γιος',
        'mum': 'Συμπεθέρα',
        'dad': 'Συμπέθερος',
        'niece': 'Εγγονή',
        'nephew': 'Εγγονός',
        'cousin': None,
        'stray': None,
        'his_dad': None,
      },
    )
    for viewer, relation in (
      ('husband', 'Μπαμπάς'),
      ('sis', 'Πεθερός'),
      ('bro', 'Πεθερός αδερφής'),
      ('mum', 'Συμπέθερος'),
      ('niece', 'Παππούς'),
      ('nephew', 'Παππούς'),
      ('cousin', None),
      ('stray', None),
    ):
      self.check(people, viewer, {'his_dad': relation})

  def test_whose_parents_they_are_with_two_sisters(self):
    # One husband, and nobody said whose.
    people = family(
      one='sister', two='sister', husband='sister-husband', his_mum='sister-mother-in-law'
    )
    self.check(people, 'his_mum', {'husband': 'Γιος', 'one': None, 'keeper': 'Αδερφός νύφης'})
    self.check(people, 'one', {'his_mum': None})
    people = family(
      one='sister', two='sister', husband=('sister-husband', 'two'), his_mum='sister-mother-in-law'
    )
    self.check(people, 'one', {'his_mum': 'Πεθερά αδερφής'})
    self.check(people, 'two', {'his_mum': 'Πεθερά'})
    self.check(people, 'his_mum', {'one': 'Αδερφή νύφης', 'two': 'Νύφη'})
    # Two husbands: they can be of either.
    people = family(
      one='sister',
      two='sister',
      husband=('sister-husband', 'two'),
      other=('sister-husband', 'one'),
      his_mum='sister-mother-in-law',
    )
    self.check(people, 'his_mum', {'husband': None, 'one': None, 'keeper': 'Αδερφός νύφης'})
    self.check(people, 'two', {'his_mum': None})

  def test_the_side_of_the_wife(self):
    people = family(
      mum='mother',
      sis='sister',
      wife='wife',
      inlaw='father-in-law',
      hers='brother-in-law',
      hers2='sister-in-law',
      son=('son', 'wife'),
      girl='daughter',
      nephew=('nephew', 'hers'),
      niece=('niece', 'sis'),
    )
    self.check(
      people,
      'wife',
      {
        'hers': 'Αδερφός',
        'inlaw': 'Μπαμπάς',
        'nephew': 'Ανιψιός',
        'niece': 'Ανιψιά',
        'sis': 'Κουνιάδα',
        'mum': 'Πεθερά',
      },
    )
    # In Greek a sister's husband and a husband's brother are not the same.
    self.check(people, 'hers', {'keeper': 'Άντρας αδερφής', 'wife': 'Αδερφή'})
    self.check(people, 'hers', {'inlaw': 'Μπαμπάς', 'son': 'Ανιψιός', 'girl': None})
    self.check(people, 'hers2', {'hers': 'Αδερφός', 'nephew': 'Ανιψιός', 'mum': None})
    self.check(people, 'sis', {'wife': 'Γυναίκα αδερφού', 'hers': None})
    self.check(people, 'son', {'hers': 'Θείος', 'nephew': 'Ξάδερφος', 'niece': 'Ξαδέρφη'})
    self.check(people, 'nephew', {'keeper': 'Θείος', 'wife': 'Θεία', 'hers2': 'Θεία'})
    self.check(people, 'nephew', {'inlaw': 'Παππούς', 'mum': None, 'sis': None, 'niece': None})
    self.check(people, 'niece', {'wife': 'Θεία', 'inlaw': None})
    self.check(people, 'inlaw', {'hers2': 'Κόρη', 'son': 'Εγγονός', 'nephew': 'Εγγονός'})

  def test_the_cousins_of_the_keeper(self):
    people = family(mum='mother', aunt='aunt', cousin='cousin-f', sis='sister', son='son')
    self.check(people, 'mum', {'cousin': 'Ανιψιά', 'aunt': None})
    self.check(people, 'cousin', {'mum': 'Θεία', 'sis': 'Ξαδέρφη', 'aunt': None, 'son': None})

  def test_the_uncles_of_the_small_ones(self):
    people = family(
      mum='mother',
      aunt='aunt',
      sis='sister',
      husband='sister-husband',
      his_mum='sister-mother-in-law',
      bro='brother',
      hers=('niece', 'sis'),
      his=('nephew', 'bro'),
      mine='daughter',
      stray='nephew',
    )
    for name, uncles in (
      ('hers', {'keeper', 'bro'}),
      ('his', {'keeper', 'sis', 'husband'}),
      ('mine', {'sis', 'husband', 'bro'}),
      # Nobody has said whose they are: the rest could be their parents.
      ('stray', {'keeper'}),
    ):
      found = kin.uncles_of(people[name], people.values())
      self.assertEqual({one.id for one in found}, uncles, name)

  def test_the_parents_of_the_small_ones(self):
    people = family(
      sis='sister',
      husband='sister-husband',
      bro='brother',
      hers=('niece', 'sis'),
      theirs=('nephew', 'husband'),
      his=('nephew', 'bro'),
      stray='nephew',
    )
    for name, parents in (
      ('hers', ['sis', 'husband']),
      ('theirs', ['sis', 'husband']),
      ('his', ['bro']),
      ('stray', []),
      ('sis', []),
    ):
      found = kin.parents_of(people[name], people.values())
      self.assertEqual([one.id for one in found], parents, name)

  def test_only_somebody_who_can_be_it_counts_as_a_parent(self):
    people = family(sis='sister', girl=('daughter', 'sis'), mum='mother')
    self.check(people, 'sis', {'girl': 'Ανιψιά'})

  def test_a_parent_who_is_gone(self):
    people = family(mum='mother', kid=('niece', 'nobody'))
    self.check(people, 'kid', {'keeper': 'Θείος', 'mum': None})

  def test_everyone_is_called_as_it_is_said(self):
    for name, called in (
      ('Πέτρος', 'Πέτρο'),
      ('Αντώνης', 'Αντώνη'),
      ('Κώστας', 'Κώστα'),
      ('Αλέξανδρος', 'Αλέξανδρε'),
      ('Κωνσταντίνος', 'Κωνσταντίνε'),
      ('Μάρκος', 'Μάρκο'),
      ('Μανώλης', 'Μανώλη'),
      ('Γιαννάκος', 'Γιαννάκο'),
      ('Παππούς', 'Παππού'),
      ('Θείος Πέτρος', 'Θείε Πέτρο'),
      ('Άρης', 'Άρη'),
      ('ΠΕΤΡΟΣ', 'ΠΕΤΡΟΣ'),
      ('Μπάμπης 2', 'Μπάμπη 2'),
      ('Chris', 'Chris'),
    ):
      self.assertEqual(kin.vocative(name, 'm'), called)
    for name in ('Μαρία', 'Θεία Ρένα', 'Χάρις', 'Αγγελική'):
      self.assertEqual(kin.vocative(name, 'f'), name)


if __name__ == '__main__':
  unittest.main()
