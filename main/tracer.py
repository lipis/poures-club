"""There is a pattern in every phone number, and this finds it: the digits of a constant, a sum
that is right, a word on the keys, the same thing backwards. The Agents see theirs on the page
of their club, found by the trace program from the start of The Matrix ("find different patterns
from phones", 2026-12-30).

1. It works on the number that is saved, every time that somebody looks. Nobody types a
   pattern and none is ever saved, so what the page says is always true of the number (finds).
2. No two Agents have the same one (pick), as with the animals of whoever runs: the rarest is
   heard first, and then neither the pattern nor its owner is there for the next one. With
   every one that is given, the others of its kind are worth less. Whoever is left at the end
   is somewhere in the decimals of √3, or of √5, or of √6: everybody is (_decimals).
3. The odds are of a number that nobody chose. The first digits are the same for a whole
   country, so they say nothing and they don't count (GIVEN).
4. A phone number is private, and so is its pattern, because some of them give all of it away.
   Whoever has the number already sees the pattern as well (User.sees_phone_of). The other
   Agents see it once its owner has answered the one question on their card: was it chance, or
   did they ask for it? Even then they get only the digits that make it, and the rest are dead
   pixels (cells).
5. An answer goes with that number and that pattern alone (mark). Whoever has answered keeps
   theirs, and with another number everything starts over.

What the page asks and saves is in control/tracer.py. The texts are Greek source text. All of
this is pure, and there is no real number in it."""

import collections
import decimal
import functools
import http
import itertools
import math
import zlib

from decimal import Decimal

import i18n

from i18n import gettext as _

# How many digits are the same for everybody, by country code: a mobile in Greece starts with 69.
GIVEN = {30: 2}

# kind, key: what it is, and no two Agents have the same two. spans: ((from, to), …), the digits
# that make it, part by part; none for something about the whole number. label: the short of it.
# line: what there is to say, with its blanks. odds: one in how many numbers falls like this, 1
# when all of them do. score: how good it is next to the others. says_all: whoever knows the
# label knows the number. proof: how a constant goes on.
Find = collections.namedtuple(
  'Find', 'kind key spans label line blanks odds score says_all proof', defaults=(False, '')
)

# In how many ways and places each kind can turn up, as a power of ten. The odds without this
# are about how rare it is to have anything like it, and that is the score.
COMMON = {
  'constant': 2,
  'sequence': 1.7,
  'word': 1.8,
  'film': 1.4,
  'http': 2,
  'power': 2.8,
  'equation': 1.3,
  'steps': 0.3,
  'repeat': 0.8,
  'often': 0.2,
  'twice': 0.8,
  'pairs': 0.7,
  'mirror': 0.9,
  'decimals': 1.5,
}


###############################################################################
# Constants, and their decimals
###############################################################################
DEEP = 4000  # decimals to look in. Python makes no text out of more than 4,300 digits.
# Every constant in here never ends, and somebody has proved it: the line about them says so.
ZETA_3 = '1.202056903159594285399738161511'  # Apéry, 1978


def _arctan(x, one):
  """The arctangent of 1/x, in ones."""
  term = total = one // x
  for n in itertools.count(3, 2):
    term //= x * x
    if not term:
      return total
    total += term // n if n % 4 == 1 else -(term // n)


@functools.cache
def decimals(name, places=DEEP):
  """What comes after the point: of π, of φ, or of a root such as √2."""
  one = 10**places
  if name == 'π':  # as John Machin did it, 1706
    more = one * 10**10
    value = 4 * (4 * _arctan(5, more) - _arctan(239, more)) // 10**10
  elif name == 'φ':
    value = (one + math.isqrt(5 * one * one)) // 2
  else:
    value = math.isqrt(int(name[1:]) * one * one)
  return str(value % one).zfill(places)


def _endless():
  """The names that decimals() knows. There is one for everybody."""
  yield from ('π', 'φ')
  yield from (f'√{n}' for n in itertools.count(2) if math.isqrt(n) ** 2 != n)


@functools.cache
def constants():
  with decimal.localcontext(prec=30):
    pi = 3 + Decimal('0.' + decimals('π', 30))
    return {
      'π': +pi,
      'e': Decimal(1).exp(),
      'φ': (1 + Decimal(5).sqrt()) / 2,
      '√2': Decimal(2).sqrt(),
      '√3': Decimal(3).sqrt(),
      '√5': Decimal(5).sqrt(),
      '2π': 2 * pi,
      'π²': pi * pi,
      'ln 2': Decimal(2).ln(),
      'ln 10': Decimal(10).ln(),
      'log 2': Decimal(2).log10(),
      'ζ(3)': Decimal(ZETA_3),
    }


@functools.cache
def _first(name, size):
  """The first digits of a constant, so many of them: cut there, and with the last one
  rounded."""
  value = constants()[name]
  step = Decimal(1).scaleb(value.adjusted() - size + 1)
  return value.quantize(step, decimal.ROUND_DOWN), value.quantize(step, decimal.ROUND_HALF_UP)


def _digits(value):
  return str(value).replace('.', '').lstrip('0')


###############################################################################
# What else there is to find
###############################################################################
LEAST = 4  # digits, for anything that three of them would have by chance


def _primes(below):
  return [n for n in range(2, below) if all(n % d for d in range(2, math.isqrt(n) + 1))]


def _fibonacci(below):
  terms = [1, 1]
  while terms[-1] < below:
    terms.append(terms[-2] + terms[-1])
  return terms


SEQUENCES = {
  'primes': _primes(1000),
  'fibonacci': _fibonacci(1000),
  'squares': [n**2 for n in range(1, 32)],
  'cubes': [n**3 for n in range(1, 10)],
  'triangles': [n * (n + 1) // 2 for n in range(1, 45)],
  'factorials': [math.factorial(n) for n in range(1, 8)],
  'twos': [2**n for n in range(14)],
  'threes': [3**n for n in range(9)],
}


def _powers(below=10**8):
  """{'1764': (42, 2)}, each with the smallest base that makes it."""
  found = {}
  for exponent in range(2, below.bit_length()):
    for base in itertools.count(2):
      value = base**exponent
      if value >= below:
        break
      if value >= 10 ** (LEAST - 1):
        found[str(value)] = min((base, exponent), found.get(str(value), (base, exponent)))
  return found


POWERS = _powers()
HIGH = str.maketrans('0123456789', '⁰¹²³⁴⁵⁶⁷⁸⁹')

# The letters on the keys of a phone. In Greece they have both alphabets.
KEYS = {
  letter: str(key)
  for alphabet in ('ABC DEF GHI JKL MNO PQRS TUV WXYZ', 'ΑΒΓ ΔΕΖ ΗΘΙ ΚΛΜ ΝΞΟ ΠΡΣ ΤΥΦ ΧΨΩ')
  for key, letters in enumerate(alphabet.split(), 2)
  for letter in letters
}
# Nobody's name is in here, and nothing that somebody wouldn't want to be told.
WORDS = (
  'MATRIX ORACLE POTATO PYTHON RABBIT ΠΟΥΡΕΣ ΠΑΤΑΤΑ'
  ' AGENT PIXEL LINUX HELLO WORLD SMITH SPOON CHIPS FRIES'
  ' ROOT SUDO CODE BASH HACK DATA LOOP BYTE EXIT ZION PILL BOSS ΓΚΟΛ ΟΥΖΟ ΦΕΤΑ ΓΕΙΑ'
  ' NEO BUG GIT BOT RAM CPU GPU API SQL VIM LOL ΝΑΙ ΟΧΙ'
).split()

# What a web server answers, when it sounds like somebody's phone. Python has their names.
HTTP = (200, 302, 402, 404, 408, 409, 410, 418, 425, 429, 451, 503, 508)

FILMS = {
  '101': 'Το δωμάτιο του Neo.',
  '303': 'Το δωμάτιο της Trinity.',
  '007': 'Με άδεια να τηλεφωνεί.',
}


###############################################################################
# The finders: each goes through a number and says what it has found in there
###############################################################################
def _free(spans, given):
  """How many of the digits in there could have been anything."""
  return sum(max(0, to - max(at, given)) for at, to in spans)


def _found(kind, key, spans, label, line, odds, says_all=False, proof='', **blanks):
  score = math.log10(odds) - COMMON.get(kind, 0)
  return Find(kind, str(key), spans, label, line, blanks, odds, score, says_all, proof)


def _cut(at, to, size):
  """((at, at + size), …) up to there."""
  return tuple((i, i + size) for i in range(at, to, size))


def _pieces(n, least=LEAST):
  """(from, to, the digits in there) of all there is."""
  for at in range(len(n)):
    for to in range(at + least, len(n) + 1):
      yield at, to, n[at:to]


def _in_constants(n, given):
  """A constant from its first digit on. Where the number ends, its last digit may be rounded:
  there was no room for the next one."""
  for name, (at, to, piece) in itertools.product(constants(), _pieces(n)):
    cut, rounded = _first(name, to - at)
    ends = to == len(n)
    if piece == _digits(cut):
      proof = f'{name} = {cut}…'
    elif ends and piece == _digits(rounded):
      proof = f'{name} ≈ {rounded}'
    else:
      continue
    # 690π, but 690 2π.
    before = n[:at] + (' ' if at and name[0] in '2l' else '') if ends else ''
    yield _found(
      'constant',
      name,
      ((at, to),),
      before + name,
      'Όποιος θυμάται το {short}, ξέρει όλο το νούμερο.'
      if ends
      else 'Εκεί μέσα αρχίζει το {short}. Δεν τελειώνει πουθενά.',
      10 ** _free([(at, to)], given),
      says_all=ends,
      proof=proof,
      short=before + name,
    )


def _in_sequences(n, given):
  """Three terms or more, one after the other."""
  for (name, terms), at in itertools.product(SEQUENCES.items(), range(len(n))):
    for first in range(len(terms)):
      to, spans = at, []
      for term in terms[first:]:
        if not n.startswith(str(term), to):
          break
        spans.append((to, to := to + len(str(term))))
      if len(spans) >= 3 and to - at >= LEAST:
        yield _found(
          'sequence',
          name,
          tuple(spans),
          ' '.join(n[i:j] for i, j in spans) + '…',
          'Έχει συνέχεια. Τι έρχεται μετά;',
          10 ** _free(spans, given),
        )


def _in_steps(n, given):
  """2468, or 121518: up or down, by as much every time."""
  for size, at in itertools.product((1, 2, 3), range(len(n))):
    parts = [n[i : i + size] for i in range(at, len(n) - size + 1, size)]
    if size > 1:
      parts = list(itertools.takewhile(lambda part: part[0] != '0', parts))
    terms = [int(part) for part in parts]
    steps = [after - before for before, after in itertools.pairwise(terms)]
    step, run = next(itertools.groupby(steps), (0, ()))
    count = 1 + len(list(run))
    if count < 3 or count * size < LEAST or not step:
      continue
    # Everybody sees that 25 50 75 goes up. That 93 72 51 goes down, nobody.
    if abs(step) > 12 and abs(step) != min(terms[:count]):
      continue
    to = at + count * size
    yield _found(
      'steps',
      f'{size} {step}',
      ((at, to),) if size == 1 else _cut(at, to, size),
      ' '.join(parts[:count]),
      'Ανεβαίνει ανά {n}, χωρίς ασανσέρ.' if step > 0 else 'Κατεβαίνει ανά {n}, από τις σκάλες.',
      # The first two of them are free, and the rest follow.
      10 ** min(_free([(at, to)], given), (count - 2) * size),
      n=abs(step),
    )


def _in_equations(n, given):
  """7856, and 5678: a sum with what it makes after it, or before it."""
  for at, *sizes in itertools.product(range(len(n)), (1, 2, 3), (1, 2, 3), (1, 2, 3, 4)):
    spans = tuple(itertools.pairwise(itertools.accumulate(sizes, initial=at)))
    if spans[-1][1] > len(n) or any(n[i] == '0' for i, _j in spans):
      continue
    first, middle, last = (int(n[i:j]) for i, j in spans)
    for a, b, makes, after in ((first, middle, last, True), (middle, last, first, False)):
      if min(a, b) < 2 or makes < 10:
        continue
      for sign, is_right in (
        ('^', b < 14 and a**b == makes),
        ('×', a * b == makes),
        ('+', a + b == makes),
      ):
        if is_right:
          left = f'{a}{str(b).translate(HIGH)}' if sign == '^' else f'{a} {sign} {b}'
          yield _found(
            'equation',
            sign,
            spans,
            f'{left} = {makes}' if after else f'{makes} = {left}',
            'Κάνει πράξεις μόνο του. Τις ελέγξαμε.',
            10 ** min(_free(spans, given), len(str(makes))),
          )


def _in_powers(n, given):
  for at, to, piece in _pieces(n):
    if piece in POWERS:
      base, exponent = POWERS[piece]
      power = f'{base}{str(exponent).translate(HIGH)}'
      yield _found(
        'power',
        power,
        ((at, to),),
        f'{power} = {piece}',
        'Έχει κρυφές δυνάμεις.',
        10 ** _free([(at, to)], given),
      )


def _in_repeats(n, given):
  """777, and four sixes wherever they are."""
  at = 0
  for digit, run in itertools.groupby(n):
    span = (at, at := at + len(list(run)))
    size = span[1] - span[0]
    if size >= 3:
      yield _found(
        'repeat',
        digit,
        (span,),
        digit * size,
        'Το ίδιο πλήκτρο {n} φορές. Το δάχτυλο ξεκουράζεται.',
        10 ** min(_free([span], given), size - 1),
        n=size,
      )
  for digit in sorted(set(n)):
    places = [i for i, other in enumerate(n) if other == digit]
    if len(places) >= 4:
      yield _found(
        'often',
        digit,
        tuple((i, i + 1) for i in places),
        ' '.join(digit for _i in places),
        'Το {digit}, {n} φορές. Κάποιος το συμπαθεί.',
        # Counted, over a million made-up numbers.
        {4: 9, 5: 75}.get(len(places), 900),
        digit=digit,
        n=len(places),
      )


def _in_blocks(n, given):
  """5252, 3399 and 5335."""
  for at, to, piece in _pieces(n):
    if len(set(piece)) == 1:
      continue
    free = _free([(at, to)], given)
    for size in range(2, len(piece) // 2 + 1):
      times = len(piece) // size
      if piece == piece[:size] * times:
        yield _found(
          'twice',
          '',
          _cut(at, to, size),
          ' '.join([piece[:size]] * times),
          'Το λέει {n} φορές, για όποιον δεν άκουσε.',
          10 ** min(free, size * (times - 1)),
          n=times,
        )
    pairs = [piece[i : i + 2] for i in range(0, len(piece), 2)]
    if all(pair == pair[0] * 2 for pair in pairs):
      yield _found(
        'pairs',
        '',
        _cut(at, to, 2),
        ' '.join(pairs),
        '{n} ζευγάρια στη σειρά. Στο πόκερ κερδίζεις και με λιγότερα.',
        10 ** min(free, len(pairs)),
        n=len(pairs),
      )
    if piece == piece[::-1]:
      odds = 10 ** min(free, len(piece) // 2)
      yield _found('mirror', '', ((at, to),), piece, 'Διαβάζεται και ανάποδα.', odds)


def _in_words(n, given):
  """What everybody can look up: on the keys, on the internet and in the films."""
  for word in WORDS:
    at = n.find(''.join(KEYS[letter] for letter in word))
    if at >= 0:
      span = (at, at + len(word))
      line = 'Αυτό γράφουν τα πλήκτρα του τηλεφώνου.'
      yield _found('word', word, (span,), word, line, 10 ** _free([span], given))
  for at, to, piece in _pieces(n, 3):
    odds = 10 ** _free([(at, to)], given)
    if piece in FILMS:
      yield _found('film', piece, ((at, to),), piece, FILMS[piece], odds)
    elif to - at == 3 and int(piece) in HTTP:
      line = 'Στο internet σημαίνει «{name}».'
      name = http.HTTPStatus(int(piece)).phrase
      yield _found('http', piece, ((at, to),), piece, line, odds, name=name)


def is_prime(n):
  """Miller and Rabin, with enough witnesses for anything that a phone can call."""
  small = _primes(42)
  if n < 2 or any(n % p == 0 for p in small):
    return n in small
  odd, twos = n - 1, 0
  while odd % 2 == 0:
    odd, twos = odd // 2, twos + 1
  for witness in small:
    powers = [pow(witness, odd * 2**i, n) for i in range(twos)]
    if powers[0] != 1 and n - 1 not in powers:
      return False
  return True


def is_happy(n):
  """Whether the squares of its digits, added up again and again, end at 1. For the rest of the
  numbers they go round and round, and always through 4."""
  while n not in (0, 1, 4):
    n = sum(int(digit) ** 2 for digit in str(n))
  return n == 1


def _in_all_of_it(n, given):
  """What is true of the number as a whole. The odds are counted too, over a million made-up
  numbers of ten digits. Only those of a prime are from Gauss."""
  value, digits = int(n), [int(digit) for digit in n]
  total, half = sum(digits), len(n) // 2
  if is_prime(value):
    line = 'Πρώτος αριθμός: δεν τον μοιράζεσαι με κανέναν.'
    yield _found('prime', '', (), '∈ ℙ', line, round(math.log(value)))
  if total == 42:
    line = 'Τα ψηφία του κάνουν 42. Η ερώτηση δεν έχει βρεθεί ακόμα.'
    yield _found('answer', '', (), 'Σ = 42', line, 37)
  if len(n) % 2 == 0 and sum(digits[:half]) * 2 == total:
    line = 'Τα δύο μισά του κάνουν το ίδιο. Στη Ρωσία ένα τέτοιο εισιτήριο είναι τυχερό.'
    yield _found('ticket', '', (), f'{total // 2} = {total // 2}', line, 27)
  if total and value % total == 0:
    line = 'Διαιρείται με το άθροισμα των ψηφίων του. Στην Ινδία το λένε harshad: δίνει χαρά.'
    yield _found('harshad', '', (), f'÷ {total}', line, 21)
  if is_happy(value):
    line = (
      'Ευτυχισμένος αριθμός: πρόσθεσε τα τετράγωνα των ψηφίων του, ξανά και ξανά, και φτάνεις'
      ' στο 1.'
    )
    yield _found('happy', '', (), ':)', line, 7)


def _decimals(n, name):
  """The longest piece of the number that is in the decimals of this one, where it comes up
  first. There is always one, so for most of them the odds are nothing to talk about."""
  deep = decimals(name)
  for size in range(len(n), 0, -1):
    places = [(deep.find(n[at : at + size]), at) for at in range(len(n) - size + 1)]
    there = [(place, at) for place, at in places if place >= 0]
    if there:
      place, at = min(there)
      chance = -math.expm1(-len(places) * (place + 1) / 10**size)
      return _found(
        'decimals',
        name,
        ((at, at + size),),
        f'{name}[{place + 1}]',
        'Το {name} το είχε πρώτο, στο {n}ο δεκαδικό του.',
        max(1, round(1 / chance)),
        name=name,
        n=place + 1,
      )


def _in_decimals(n, given):
  """In case it is somewhere really early."""
  for name in itertools.islice(_endless(), 3):
    yield _decimals(n, name)


FINDERS = (
  _in_constants,
  _in_sequences,
  _in_steps,
  _in_equations,
  _in_powers,
  _in_repeats,
  _in_blocks,
  _in_words,
  _in_all_of_it,
  _in_decimals,
)


@functools.lru_cache(maxsize=512)
def finds(n, given=0):
  """All that there is in a number, the best of it first, and the best one of each. n: its
  digits, without the code of the country. given: how many of them say nothing."""
  found = {}
  for one in itertools.chain.from_iterable(finder(n, given) for finder in FINDERS):
    known = found.get((one.kind, one.key))
    if not known or one.score > known.score:
      found[one.kind, one.key] = one
  return tuple(sorted(found.values(), key=lambda one: -one.score))


###############################################################################
# Who gets which
###############################################################################
def mark(n, one):
  """What an answer goes with: this pattern, in this number."""
  return '%08x' % zlib.crc32(f'{n} {one.kind} {one.key} {one.spans}'.encode())


def marked(n, given, wanted):
  """The pattern that somebody has answered about. None if it isn't in there, because their
  number is another one now."""
  names = itertools.islice(_endless(), 50)
  known = itertools.chain(finds(n, given), (_decimals(n, name) for name in names))
  return next((one for one in known if mark(n, one) == wanted), None) if wanted else None


def pick(numbers, answered):
  """{who: the pattern that is theirs}, no two the same. numbers: {who: (n, given)}, and of two
  equal claims the first one there wins. answered: {who: the mark of their answer}."""
  got = {}
  for who, wanted in answered.items():
    one = marked(*numbers[who], wanted)
    if one:
      got[who] = one

  while True:
    taken = {(one.kind, one.key) for one in got.values()}
    kinds = collections.Counter(one.kind for one in got.values())
    claims = [
      (one.score - kinds[one.kind], who, one)
      for who, (n, given) in numbers.items()
      if who not in got
      for one in finds(n, given)
      if (one.kind, one.key) not in taken
    ]
    if not claims:
      break
    _score, who, one = max(claims, key=lambda claim: claim[0])
    got[who] = one

  names = (name for name in _endless() if ('decimals', name) not in taken)
  while waiting := [who for who in numbers if who not in got]:
    name = next(names)
    claims = {who: _decimals(numbers[who][0], name) for who in waiting}
    who = max(waiting, key=lambda who: claims[who].score)
    got[who] = claims[who]
  return got


###############################################################################
# On the page
###############################################################################
def cells(n, one, mine):
  """[(digit, whether it is lit)], one for each digit of the number. mine: its owner sees all of
  them. For the others a digit that isn't lit is None, a dead pixel."""
  lit = {i for at, to in one.spans for i in range(at, to)}
  if one.says_all:
    lit = range(len(n))
  return [(digit if mine or i in lit else None, i in lit) for i, digit in enumerate(n)]


def caption(n, one):
  """The label again, for under the digits. Nothing when they say it themselves, as with 777."""
  lit = ''.join(n[at:to] for at, to in one.spans)
  return '' if one.label.replace(' ', '') == lit else one.label


def line(one):
  """What there is to say about it, in the language of whoever reads."""
  blanks = {
    key: i18n.format_number(value) if isinstance(value, int) else value
    for key, value in one.blanks.items()
  }
  return _(one.line, **blanks)


def proof(one):
  """How a constant goes on, with the comma or the point of whoever reads."""
  return one.proof.replace('.', i18n.SEPARATORS[i18n.get_lang()][1])
