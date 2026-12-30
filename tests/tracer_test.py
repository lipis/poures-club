"""The patterns that hide in a phone number, and who gets which (main/tracer.py). Every number in
here is made up. What the page shows of them, and to whom, is in app_test.py."""

import collections
import functools
import http
import itertools
import os
import random
import re
import sys
import unittest
from unittest import mock

MAIN = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'main')
sys.path.insert(0, MAIN)

import i18n  # noqa: E402
import tracer  # noqa: E402

LOW = str.maketrans('⁰¹²³⁴⁵⁶⁷⁸⁹', '0123456789')


def made_up(seed, count):
  chance = random.Random(seed)
  return ['69%08d' % chance.randrange(10**8) for _i in range(count)]


@functools.cache
def many():
  """All that there is in a lot of numbers, for whoever has to see every kind of it."""
  return {n: tracer.finds(n, 2) for n in made_up(2026, 1500)}


def find(n, kind, given=2):
  """What there is of this kind in a number, or None."""
  return next((one for one in tracer.finds(n, given) if one.kind == kind), None)


def lit(n, one):
  return [n[at:to] for at, to in one.spans]


class ConstantsTest(unittest.TestCase):
  def test_the_decimals_are_the_right_ones(self):
    pi = tracer.decimals('π')
    self.assertEqual(pi[:30], '141592653589793238462643383279')
    # Six nines in a row, sooner than anybody would expect them.
    self.assertEqual(pi.index('999999') + 1, 762)
    self.assertEqual(tracer.decimals('φ')[:12], '618033988749')
    self.assertEqual(tracer.decimals('√2')[:12], '414213562373')
    self.assertEqual(tracer.decimals('√11')[:12], '316624790355')

  def test_only_what_never_ends_is_in_the_decimals(self):
    names = list(itertools.islice(tracer._endless(), 9))
    self.assertEqual(names, ['π', 'φ', '√2', '√3', '√5', '√6', '√7', '√8', '√10'])

  def test_a_number_that_ends_with_a_constant_is_easy_to_remember(self):
    one = tracer.finds('6903141592', 2)[0]
    self.assertEqual((one.kind, one.label, one.spans), ('constant', '690π', ((3, 10),)))
    self.assertEqual(one.odds, 10_000_000)
    self.assertTrue(one.says_all)
    self.assertEqual(one.proof, 'π = 3.141592…')

  def test_its_last_digit_may_be_rounded(self):
    one = tracer.finds('6901618034', 2)[0]
    self.assertEqual((one.label, one.proof), ('690φ', 'φ ≈ 1.618034'))
    # But not in the middle, where the next digit had its place.
    one = tracer.finds('6916180341', 2)[0]
    self.assertEqual((one.label, one.spans, one.proof), ('φ', ((2, 8),), 'φ = 1.61803…'))

  def test_a_constant_in_the_middle_gives_nothing_away(self):
    one = find('6903141577', 'constant')
    self.assertEqual((one.label, one.spans, one.says_all), ('π', ((3, 8),), False))

  def test_each_of_them_is_found_cut_and_rounded(self):
    for name in tracer.constants():
      for value in tracer._first(name, 7):
        n = '690' + tracer._digits(value)
        with self.subTest(n):
          one = tracer.finds(n, 2)[0]
          self.assertEqual((one.kind, one.key), ('constant', name))
          self.assertEqual(one.label.replace(' ', ''), '690' + name.replace(' ', ''))
          self.assertIn(str(value), one.proof)

  def test_a_name_that_starts_with_a_digit_stands_apart(self):
    self.assertEqual(tracer.finds('6906283185', 2)[0].label, '690 2π')


class FindsTest(unittest.TestCase):
  def test_what_there_is_to_find(self):
    for n, kind, label, parts, odds in (
      ('6900235790', 'sequence', '2 3 5 7…', ['2', '3', '5', '7'], 10_000),
      ('6905711900', 'sequence', '5 7 11…', ['5', '7', '11'], 10_000),
      ('6900112350', 'sequence', '1 1 2 3 5…', ['1', '1', '2', '3', '5'], 100_000),
      ('6901625360', 'sequence', '16 25 36…', ['16', '25', '36'], 1_000_000),
      ('6907246811', 'steps', '2 4 6 8', ['2468'], 100),
      ('6907986511', 'steps', '9 8 7', None, None),
      ('6907987611', 'steps', '9 8 7 6', ['9876'], 100),
      ('6901215181', 'steps', '12 15 18', ['12', '15', '18'], 100),
      ('6902550751', 'steps', '25 50 75', ['25', '50', '75'], 100),
      ('6900937251', 'steps', '93 72 51', None, None),
      ('6900785611', 'equation', '7 × 8 = 56', ['7', '8', '56'], 100),
      ('6900567811', 'equation', '56 = 7 × 8', ['56', '7', '8'], 100),
      ('6900253200', 'equation', '2⁵ = 32', ['2', '5', '32'], 100),
      ('6901251700', 'equation', '12 + 5 = 17', ['12', '5', '17'], 100),
      ('6901176418', 'power', '42² = 1764', ['1764'], 10_000),
      ('6900409611', 'power', '2¹² = 4096', ['4096'], 10_000),
      ('6901777204', 'repeat', '777', ['777'], 100),
      ('6961626921', 'often', '6 6 6 6', ['6', '6', '6', '6'], 9),
      ('6904525217', 'twice', '52 52', ['52', '52'], 100),
      ('6901235123', 'twice', None, None, None),
      ('6901231234', 'twice', '123 123', ['123', '123'], 1000),
      ('6901339942', 'pairs', '33 99', ['33', '99'], 100),
      ('6901533542', 'mirror', '5335', ['5335'], 100),
      ('6901536351', 'mirror', '1536351', ['1536351'], 1000),
      ('6900284710', 'word', 'BUG', ['284'], 1000),
      ('6907687370', 'word', 'ΠΟΥΡΕΣ', ['768737'], 1_000_000),
      ('6941200538', 'word', 'ΟΧΙ', ['694'], 10),
      ('6901303572', 'film', '303', ['303'], 1000),
      ('6950075132', 'film', '007', ['007'], 1000),
      ('6901140457', 'http', '404', ['404'], 1000),
    ):
      with self.subTest(n + ' ' + kind):
        one = find(n, kind)
        if parts is None:
          self.assertIsNone(one)
          continue
        self.assertEqual((one.label, lit(n, one), one.odds), (label, parts, odds))

  def test_the_first_digits_of_a_country_are_no_surprise(self):
    """There one in ten has said no before anybody asked."""
    self.assertEqual(find('6941200538', 'word').odds, 10)
    self.assertEqual(find('6941200538', 'word', given=0).odds, 1000)

  def test_what_is_true_of_the_whole_number(self):
    for n, kind, label in (
      ('6900000013', 'prime', '∈ ℙ'),
      ('6900009990', 'answer', 'Σ = 42'),
      ('6903075600', 'ticket', '18 = 18'),
      ('6900000000', 'harshad', '÷ 15'),
      ('6900000040', 'happy', ':)'),
    ):
      with self.subTest(kind):
        one = find(n, kind)
        self.assertEqual((one.label, one.spans), (label, ()))
        self.assertIsNone(find(str(int(n) + 1), kind))

  def test_everything_that_it_says_is_true(self):
    """Each pattern in a lot of numbers, worked out again in another way."""
    seen = set()
    for n, found in many().items():
      for one in found:
        parts, plain = lit(n, one), one.label.translate(LOW)
        seen.add(one.kind)
        with self.subTest(f'{n} {one.kind} {one.label}'):
          if one.kind == 'equation':
            sign = one.key if one.key != '^' else ''
            left, right = re.sub('[²³⁴⁵⁶⁷⁸⁹¹⁰]+', self.power, one.label).split(' = ')
            if sign:
              self.assertIn(sign, one.label)
            self.assertEqual(eval(left.replace('×', '*')), eval(right.replace('×', '*')))
            self.assertEqual(''.join(parts), re.sub(r'\D', '', plain))
          elif one.kind == 'power':
            left, right = re.sub('[²³⁴⁵⁶⁷⁸⁹¹⁰]+', self.power, one.label).split(' = ')
            self.assertEqual([eval(left)], [int(part) for part in parts])
            self.assertEqual([right], parts)
          elif one.kind == 'prime':
            self.assertTrue(all(int(n) % d for d in range(2, 84_000)))
          elif one.kind == 'happy':
            total = int(n)
            for _i in range(30):
              total = sum(int(digit) ** 2 for digit in str(total))
            self.assertEqual(total, 1)
          elif one.kind == 'answer':
            self.assertEqual(sum(map(int, n)), 42)
          elif one.kind == 'ticket':
            self.assertEqual(sum(map(int, n[:5])), sum(map(int, n[5:])))
          elif one.kind == 'harshad':
            self.assertEqual(int(n) % int(one.label[2:]), 0)
          elif one.kind == 'http':
            self.assertEqual(http.HTTPStatus(int(parts[0])).phrase, one.blanks['name'])
          elif one.kind == 'decimals':
            deep, place = tracer.decimals(one.key), one.blanks['n']
            self.assertEqual(deep[place - 1 : place - 1 + len(parts[0])], parts[0])
            self.assertEqual(deep.index(parts[0]), place - 1)
          elif one.kind == 'mirror':
            self.assertEqual(parts[0], parts[0][::-1])
          elif one.kind in ('repeat', 'often'):
            self.assertEqual(set(''.join(parts)), {one.key})
          elif one.kind == 'twice':
            self.assertEqual(len(set(parts)), 1)
          elif one.kind == 'pairs':
            self.assertTrue(all(len(part) == 2 and len(set(part)) == 1 for part in parts))
          elif one.kind == 'steps':
            terms = [int(term) for term in one.label.split()]
            steps = {after - before for before, after in itertools.pairwise(terms)}
            self.assertEqual(steps, {int(one.key.split()[1])})
    # Those are all of them, so each has been looked at.
    self.assertEqual(seen, set(tracer.COMMON) | {'prime', 'answer', 'ticket', 'harshad', 'happy'})

  def power(self, found):
    return '**' + found[0].translate(LOW)

  def test_the_odds_are_what_happens(self):
    """Those that somebody has counted. They are of a mobile in Greece."""
    numbers, found = made_up(42, 10_000), collections.defaultdict(dict)
    for n in numbers:
      for one in itertools.chain(tracer._in_all_of_it(n, 2), tracer._in_repeats(n, 2)):
        found[one.kind].setdefault(n, one)
    for kind, odds in (
      ('happy', 7),
      ('often', 9),
      ('harshad', 21),
      ('prime', 23),
      ('ticket', 27),
      ('answer', 37),
    ):
      with self.subTest(kind):
        self.assertEqual(min(one.odds for one in found[kind].values()), odds)
        self.assertAlmostEqual(len(found[kind]) / len(numbers), 1 / odds, delta=0.015)

  def test_a_number_from_anywhere(self):
    for n in ('0', '7', '11', '12345678', '447400123456', '000000000000000'):
      with self.subTest(n):
        self.assertTrue(tracer.pick({1: (n, 1)}, {})[1].label)


class PickTest(unittest.TestCase):
  def crew(self, seed, size=16):
    return {who: (n, 2) for who, n in enumerate(made_up(seed, size))}

  def test_everybody_has_one_and_no_two_are_the_same(self):
    for seed in range(12):
      crew = self.crew(seed)
      got = tracer.pick(crew, {})
      self.assertEqual(set(got), set(crew))
      self.assertEqual(len({(one.kind, one.key) for one in got.values()}), len(crew))

  def test_more_of_them_than_there_are_patterns(self):
    crew = {who: ('6900000000', 2) for who in range(30)}
    got = tracer.pick(crew, {})
    self.assertEqual(len({(one.kind, one.key) for one in got.values()}), 30)

  def test_nobody(self):
    self.assertEqual(tracer.pick({}, {}), {})

  def test_the_rarest_goes_first(self):
    crew = {1: ('6901777204', 2), 2: ('6901777205', 2), 3: ('6903141592', 2)}
    # They both have the same key three times. One gets it, and the other something else.
    self.assertEqual([find(crew[who][0], 'repeat').label for who in (1, 2)], ['777', '777'])
    labels = [one.label for _who, one in sorted(tracer.pick(crew, {}).items())]
    self.assertEqual((labels.count('777'), labels[2]), (1, '690π'))

  def test_whoever_has_answered_keeps_theirs(self):
    """A pattern doesn't change under somebody who has let the others see it, whoever comes."""
    for seed in range(6):
      crew = self.crew(seed, 8)
      got = tracer.pick(crew, {})
      answered = {who: tracer.mark(crew[who][0], got[who]) for who in range(4)}
      more = {**{100 + who: number for who, number in self.crew(seed + 50, 8).items()}, **crew}
      again = tracer.pick(more, answered)
      self.assertEqual([again[who] for who in range(4)], [got[who] for who in range(4)])
      self.assertEqual(len({(one.kind, one.key) for one in again.values()}), 16)

  def test_an_answer_is_about_one_number(self):
    crew = {1: ('6901533542', 2)}
    mark = tracer.mark(crew[1][0], tracer.pick(crew, {})[1])
    self.assertEqual(tracer.marked('6901533542', 2, mark).label, '5335')
    # The same pattern, in the same place of another number.
    self.assertIsNone(tracer.marked('6901533541', 2, mark))
    self.assertIsNone(tracer.marked('6901533542', 2, ''))


class PageTest(unittest.TestCase):
  def test_the_others_get_only_what_is_lit(self):
    n = '6901533542'
    one = find(n, 'mirror')
    others = tracer.cells(n, one, mine=False)
    self.assertEqual([digit for digit, _lit in others], [None] * 4 + list('5335') + [None] * 2)
    mine = tracer.cells(n, one, mine=True)
    self.assertEqual([digit for digit, _lit in mine], list(n))
    self.assertEqual([is_lit for _digit, is_lit in mine], [is_lit for _digit, is_lit in others])

  def test_something_about_the_whole_number_lights_nothing(self):
    n = '6900000013'
    self.assertEqual(tracer.cells(n, find(n, 'prime'), mine=False), [(None, False)] * 10)
    self.assertEqual(tracer.cells(n, find(n, 'prime'), mine=True), [(d, False) for d in n])

  def test_whoever_knows_the_label_has_the_number(self):
    n = '6903141592'
    self.assertEqual(tracer.cells(n, find(n, 'constant'), mine=False), [(d, True) for d in n])

  def test_nothing_is_said_twice(self):
    for n, kind, caption in (
      ('6901777204', 'repeat', ''),
      ('6901533542', 'mirror', ''),
      ('6901215181', 'steps', ''),
      ('6900785611', 'equation', '7 × 8 = 56'),
      ('6900284710', 'word', 'BUG'),
      ('6900235790', 'sequence', '2 3 5 7…'),
    ):
      self.assertEqual(tracer.caption(n, find(n, kind)), caption)

  def test_every_line_is_in_every_language(self):
    lines = {one.line for found in many().values() for one in found}
    lines |= {one.line for n in ('6903141592', '6903141577') for one in tracer.finds(n, 2)}
    lines |= set(tracer.FILMS.values())
    self.assertGreater(len(lines), 20)
    for lang, words in i18n.WORDS.items():
      self.assertEqual([line for line in lines if line not in words], [], lang)

  def test_numbers_are_written_as_everybody_writes_them(self):
    one = find('6903141592', 'constant')
    deep = tracer._decimals('6904831277', 'π')
    for lang, proof, place in (
      ('el', 'π = 3,141592…', '2.112'),
      ('en', 'π = 3.141592…', '2,112'),
    ):
      with mock.patch.object(i18n, 'get_lang', return_value=lang):
        self.assertEqual(tracer.proof(one), proof)
        said = tracer.line(deep._replace(blanks={'name': 'π', 'n': 2112}))
        self.assertIn(place, said)

  def test_the_words_have_only_letters_that_a_phone_has(self):
    for word in tracer.WORDS:
      self.assertTrue(set(word) <= set(tracer.KEYS), word)
    self.assertEqual(len(set(tracer.WORDS)), len(tracer.WORDS))


if __name__ == '__main__':
  unittest.main()
