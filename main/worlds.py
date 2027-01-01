"""The worlds of Panta Rhei: what each club makes of a member's life (Lipis,
2026-12-23). Round numbers are nobody's; an Agent waits for a power of two, a
poker player for four of a kind, a cyclist wants to know how far the Moon is,
and on Trails a life goes up a metre a week and in the Snow down. A world is what the club sees in
today, and the marks of a life: the ones that went by and the ones it is coming
to.

The marks are the same for everyone, so they are tables here; only their
moments are a member's own. All of it goes by the one clock of the page, the
seconds since they were born: a number is there when the clock gets to it, and
not at midnight. The words never say "you", "he" or "she": a member reads their
own worlds and the others'.

No App Engine imports here; tests in tests/worlds_test.py.
"""

from collections import Counter
from collections import namedtuple
from datetime import timedelta
from functools import partial

import clubs
import i18n
import panta_rhei

MOST_YEARS = 110  # as far as the marks go
SHOWN = 3  # marks a world shows before today and after it

# When a life comes to a number: at 2,400 weeks, at 384,400 kilometres, or at
# 40 years and 40 days.
When = namedtuple('When', 'number unit days', defaults=(0,))
# at is the moment, and left the time until then (less than 0 once it's behind).
# title is the number, note what the club sees in it.
Mark = namedtuple('Mark', 'at left title note')
# What the club sees in today: a number, what it counts, and how. line says it
# in a few words, for the list of the others. Poker has cards in place of the
# number and the clubs of the watches distances under it. live: the number is the hours
# of the clock and runs with it; these are its decimals.
Today = namedtuple('Today', 'number what note line cards distances live', defaults=((), (), ''))
Card = namedtuple('Card', 'rank suit')
Distance = namedtuple('Distance', 'icon name done share')
# reached are the marks of this very day, all day long, whatever their hour.
# share: how much of the way from the last mark to the next one is behind.
World = namedtuple('World', 'key icon name today reached passed coming share')

CLUBS = {key: (icon, name) for key, icon, name in clubs.CLUBS}

_ = i18n.gettext
num = i18n.format_number
amount = panta_rhei.amount


###############################################################################
# A life, and when it comes to a number
###############################################################################
class Life:
  """born is in Greek time (panta_rhei.born)."""

  def __init__(self, born, now):
    self.born = born
    self.now = now
    self.start = panta_rhei.to_utc(born)
    self.today = panta_rhei.to_local(now).date()
    self.midnight = panta_rhei.midnight(self.today)
    self.tomorrow = panta_rhei.midnight(self.today + timedelta(days=1))

  def whole(self, unit):
    """The weeks, the days, the hours or the minutes so far, as on the clock."""
    step = timedelta(seconds=panta_rhei.BY_KEY[unit].seconds)
    return max((self.now - self.start) // step, 0)

  @property
  def days(self):
    return self.whole('days')

  @property
  def weeks(self):
    return self.whole('weeks')

  @property
  def years(self):
    """These go by the calendar, from one birthday to the next."""
    years = self.today.year - self.born.year
    return max(years - (self.at(When(years, 'years')) > self.now), 0)

  def at(self, when):
    if when.unit == 'years':
      birthday = panta_rhei.anniversary(self.born, when.number)
      return panta_rhei.to_utc(birthday + timedelta(days=when.days))
    unit = 'hours' if when.unit == KM else when.unit
    return self.start + timedelta(seconds=when.number * panta_rhei.BY_KEY[unit].seconds)


def _title(when):
  if when.unit == KM:
    return _('{n} χλμ.', n=num(when.number))
  if when.days:
    return _(
      '{years} και {days}', years=amount(when.number, 'years'), days=amount(when.days, 'days')
    )
  return amount(when.number, when.unit)


def _count(text, n):
  return _(text, n=num(n))


def _many(number, one, many):
  """('2.383', 'βαθμοί') and '2.383 βαθμοί'."""
  what = i18n.plural(number, one, many)
  return num(number), what, '%s %s' % (num(number), what)


def _steps(step, unit):
  """step, 2 * step, 3 * step... for as long as a life may be."""
  most = panta_rhei.YEAR * MOST_YEARS / panta_rhei.BY_KEY[unit].seconds
  return enumerate(range(step, int(most) + 1, step), 1)


###############################################################################
# Tennis: a ranking point for every week
###############################################################################
# What a week is worth on the ATP Tour (atptour.com, 2026), and the score of a
# game and of a set in years.
TENNIS = [
  (When(15, 'years'), '15-0'),
  (When(30, 'years'), '30-0'),
  (When(40, 'years'), '40-0'),
  (When(40, 'years', 40), '40-40, deuce'),
  (When(60, 'years'), '6-0, bagel'),
  (When(64, 'years'), '6-4'),
  (When(75, 'years'), '7-5'),
  (When(76, 'years'), '7-6, στο tie break'),
  (When(250, 'weeks'), 'Ένας τίτλος ATP 250'),
  (When(500, 'weeks'), 'Ένας τίτλος ATP 500'),
  (When(1000, 'weeks'), 'Ένας τίτλος Masters 1000'),
  (When(1300, 'weeks'), 'Ένας τελικός Grand Slam'),
  (When(1500, 'weeks'), 'Τα ATP Finals χωρίς ήττα'),
  (When(2000, 'weeks'), 'Ένας τίτλος Grand Slam'),
  (When(2250, 'weeks'), 'Ένα Grand Slam και ένα ATP 250'),
  (When(2500, 'weeks'), 'Ένα Grand Slam και ένα ATP 500'),
  (When(3000, 'weeks'), 'Ένα Grand Slam και ένα Masters 1000'),
  (When(3500, 'weeks'), 'Ένα Grand Slam και τα ATP Finals χωρίς ήττα'),
  (When(4000, 'weeks'), 'Δύο Grand Slam'),
  (When(5000, 'weeks'), 'Δύο Grand Slam και ένα Masters 1000'),
]


def tennis_today(life):
  number, what, line = _many(life.weeks, 'βαθμός', 'βαθμοί')
  note = _('Ένας για κάθε εβδομάδα ζωής. Ένα Grand Slam δίνει {n}.', n=num(2000))
  return Today(number, what, note, line)


###############################################################################
# Poker: the days are a hand, a card for every digit
###############################################################################
# By digit: 1 is the ace and 0 the ten.
RANKS = (
  ('δεκάρι', 'δεκάρια'),
  ('άσος', 'άσοι'),
  ('δυάρι', 'δυάρια'),
  ('τριάρι', 'τριάρια'),
  ('τεσσάρι', 'τεσσάρια'),
  ('πεντάρι', 'πεντάρια'),
  ('εξάρι', 'εξάρια'),
  ('εφτάρι', 'εφτάρια'),
  ('οχτάρι', 'οχτάρια'),
  ('εννιάρι', 'εννιάρια'),
)
SUITS = ('spade', 'heart', 'diamond', 'club')
FIVE, FOUR, FULL, STRAIGHT, THREE, TWO_PAIR, PAIR, HIGH = range(8, 0, -1)
HANDS = {
  FIVE: 'Πέντε {a}',
  FOUR: 'Καρέ {a}',
  FULL: 'Φουλ, {a} και {b}',
  STRAIGHT: 'Κέντα',
  THREE: 'Τρία {a}',
  TWO_PAIR: 'Δύο ζευγάρια, {a} και {b}',
  PAIR: 'Ζευγάρι {a}',
}


def _worth(digit):
  return {0: 10, 1: 14}.get(digit, digit)


def _read(days):
  """(which hand it is, its digits with the ones that make it first)."""
  digits = [int(digit) for digit in str(days)]
  groups = sorted(Counter(digits).items(), key=lambda it: (it[1], _worth(it[0])), reverse=True)
  times = [many for _digit, many in groups]
  # No jack, queen or king, so the ace is low here.
  line = sorted(digit or 10 for digit in digits)
  if times[0] >= 4:
    kind = FIVE if times[0] == 5 else FOUR
  elif times[:2] == [3, 2]:
    kind = FULL
  elif len(groups) == 5 and line[-1] - line[0] == 4:
    kind = STRAIGHT
  elif times[0] == 3:
    kind = THREE
  elif times[0] == 2:
    kind = TWO_PAIR if times[1:2] == [2] else PAIR
  else:
    kind = HIGH
  return kind, [digit for digit, _many_times in groups]


def hand(days):
  """'Ζευγάρι εξάρια', in the language of the moment."""
  kind, digits = _read(days)
  if kind == HIGH:
    return _('Ψηλό φύλλο, {a}', a=_(RANKS[digits[0]][0]))
  if kind == THREE and digits[0] == 1:
    return _('Τρεις άσοι')
  a, b = [_(RANKS[digit][1]) for digit in (digits * 2)[:2]]
  return _(HANDS[kind], a=a, b=b)


def strength(days):
  """The better of two hands is the bigger of these."""
  kind, digits = _read(days)
  if kind == STRAIGHT:
    return kind, [max(digit or 10 for digit in digits)]
  return kind, [_worth(digit) for digit in digits]


def cards(days):
  """16,685 is A♠ 6♥ 6♦ 8♣ 5♠. The suits go round, so there is never a flush,
  and no card comes twice (but for a fifth one of a kind)."""
  dealt = []
  for place, digit in enumerate(str(days)):
    rank = {'0': '10', '1': 'A'}.get(digit, digit)
    suits = [SUITS[(place + turn) % 4] for turn in range(4)]
    free = [suit for suit in suits if Card(rank, suit) not in dealt]
    dealt.append(Card(rank, (free or suits)[0]))
  return dealt


def _poker_marks():
  """Four of a kind, the ones to wait for: 16,666, and the four aces of
  17,111. And the straights that come in order. Any other good hand is a
  surprise for its own day."""
  marks = {digit * 1111: partial(hand, digit * 1111) for digit in range(1, 10)}
  for first in (1, 2, 3):
    for digit in range(10):
      for days in (first * 10000 + digit * 1111, first * 10111 + digit * 1000):
        marks[days] = partial(hand, days)
    marks[first * 11111] = 'Πέντε ίδια, κάποιος κλέβει'
    marks[int(''.join(str(first + step) for step in range(5)))] = 'Κέντα'
  return [(When(days, 'days'), note) for days, note in marks.items()]


def poker_today(life):
  days = life.days
  following = hand(days + 1)
  note = _(
    'Κάθε ψηφίο ένα φύλλο: {days} ζωής. Επόμενο χέρι στις {time}: {hand}.',
    days=amount(days, 'days'),
    time=panta_rhei.hour(life.at(When(days + 1, 'days'))),
    hand=following[:1].lower() + following[1:],
  )
  return Today(num(days), hand(days), note, hand(days), cards=cards(days))


def best_hands(people, now):
  """Whose days make the best hand right now, out of [(who, born)]. More than
  one when they split it, and nobody without somebody to beat."""
  dealt = [(who, strength(Life(born, now).days)) for who, born in people]
  if len(dealt) < 2:
    return []
  best = max(found for _who, found in dealt)
  return [who for who, found in dealt if found == best]


###############################################################################
# Chess: a rating point for every week
###############################################################################
# FIDE's titles by the rating they ask for, and US Chess's classes under them.
CHESS_TITLES = (
  (1200, 'Class D'),
  (1400, 'Class C'),
  (1600, 'Class B'),
  (1800, 'Class A'),
  (2000, 'Expert'),
  (2200, 'Candidate Master'),
  (2300, 'FIDE Master'),
  (2400, 'International Master'),
  (2500, 'Grandmaster'),
  (2700, 'Super grandmaster'),
)
CHESS = [(When(rating, 'weeks'), name) for rating, name in CHESS_TITLES] + [
  (When(32, 'years'), 'Όσα τα κομμάτια στη σκακιέρα'),
  (When(64, 'years'), 'Όσα τα τετράγωνα της σκακιέρας'),
  (When(2882, 'weeks'), 'Το ρεκόρ του Magnus Carlsen'),
  (When(3000, 'weeks'), 'Από εδώ και πάνω μόνο engines'),
  (When(3600, 'weeks'), 'Επίπεδο Stockfish'),
]


def chess_today(life):
  rating = num(life.weeks)
  name = next((name for least, name in reversed(CHESS_TITLES) if life.weeks >= least), None)
  note = _('Μία μονάδα rating για κάθε εβδομάδα ζωής.')
  return Today(rating, name or 'Elo', note, name or 'Elo %s' % rating)


###############################################################################
# Agents: powers of two
###############################################################################
SUPERSCRIPT = str.maketrans('0123456789', '⁰¹²³⁴⁵⁶⁷⁸⁹')


def power(n):
  """14 is '2¹⁴ = 16K'."""
  text = '2' + str(n).translate(SUPERSCRIPT)
  return text if n < 10 else '%s = %d%s' % (text, 2 ** (n % 10), 'KMG'[n // 10 - 1])


def _agents_marks():
  marks = []
  for unit in ('seconds', 'minutes', 'hours', 'days', 'weeks', 'years'):
    most = int(panta_rhei.YEAR * MOST_YEARS // panta_rhei.BY_KEY[unit].seconds)
    for n in range(1, most.bit_length()):
      note = partial(power, n)
      if (unit, n) == ('seconds', 31):
        note = '2³¹, εδώ ξεχειλίζουν τα 32 bit'  # as Unix time does in 2038
      marks.append((When(2**n, unit), note))
  return marks


def agents_today(life):
  bits = f'0b{life.days:b}'
  return Today(
    bits,
    _('{days} στο δυαδικό', days=amount(life.days, 'days')),
    _('Υπάρχουν 10 είδη ανθρώπων: όσοι ξέρουν δυαδικό και όσοι δεν ξέρουν.'),
    bits,
  )


###############################################################################
# Marathon and Cycling: distances
###############################################################################
# A kilometre for every hour of life: a slow walk that never stops.
KM = 'km'
AFRICA = 11_000  # Cairo to Cape Town, about what the Tour d'Afrique rides
EARTH = 40_075  # around the equator
MOON = 384_400  # on average, and so is the Sun
SUN = 149_597_871
RUN = 42.195
RUNS = 5000  # 210,975 km to the metre, 24 years


def _km_marks():
  laps = [
    (When(km, KM), partial(_count, '{n} γύροι της Γης', lap) if lap > 1 else 'Ο γύρος της Γης')
    for lap, km in _steps(EARTH, 'hours')
  ]
  return [
    *laps,
    (When(MOON, KM), 'Ως το Φεγγάρι'),
    (When(2 * MOON, KM), 'Ως το Φεγγάρι και πίσω'),
  ]


def _marathon_marks():
  runs = [
    (When(km, KM), partial(_count, '{n} μαραθώνιοι', RUNS * times))
    for times, km in _steps(round(RUNS * RUN), 'hours')
  ]
  return [*_km_marks(), *runs, (When(42, 'years', 195), '42,195, όσο ένας μαραθώνιος')]


def _distances(km):
  return _shares(
    km,
    ('globe-europe-africa', 'Όλη η Αφρική, Κάιρο ως Κέιπ Τάουν', AFRICA),
    ('globe2', 'Ο γύρος της Γης', EARTH),
    ('moon-fill', 'Ως το Φεγγάρι', MOON),
    ('sun-fill', 'Ως τον Ήλιο', SUN),
  )


def _shares(so_far, *lengths):
  """How many times over each of them is done, or how much of it. Cut and not rounded:
  100% is there, and not almost there."""
  found = []
  for icon, name, length in lengths:
    percent = so_far * 100 / length
    if so_far >= length:
      done = '%s×' % num(int(so_far * 10 / length) / 10, 1)
    elif percent >= 1:
      done = '%d%%' % percent
    else:
      done = '%s%%' % num(int(percent * 100) / 100, 2)
    found.append(Distance(icon, _(name), done, so_far % length / length))
  return found


def marathon_today(life):
  km = life.whole('hours')
  number, what, line = _many(int(km / RUN), 'μαραθώνιος', 'μαραθώνιοι')
  note = _('Με ένα χιλιόμετρο για κάθε ώρα ζωής: {n} χλμ.', n=num(km))
  return Today(number, what, note, line, distances=_distances(km))


def cycling_today(life):
  km = life.whole('hours')
  years = round((SUN - km) * 60 * 60 / panta_rhei.YEAR)
  hours = next(row for row in panta_rhei.reading(life.start, life.now) if row[0].key == 'hours')
  return Today(
    num(km),
    _('χλμ.'),
    _('Ένα για κάθε ώρα ζωής. Για τον Ήλιο θέλει άλλα {years}.', years=amount(years, 'years')),
    _('{n} χλμ.', n=num(km)),
    distances=_distances(km),
    live=hours[2][:2],
  )


###############################################################################
# Trails: a metre higher for every week
###############################################################################
# In metres. The mountains of a hundred years, and not all of those that are next to each
# other: a year is only 52 metres.
OLYMPUS, MONT_BLANC, EVEREST = 2918, 4807, 8849
PEAKS = [
  (1026, 'Υμηττός'),
  (1201, 'Χορτιάτης'),
  (1413, 'Πάρνηθα'),
  (1624, 'Πήλιο'),
  (1978, 'Κίσσαβος'),
  (2033, 'Άθως'),
  (2407, 'Ταΰγετος'),
  (2456, 'Ψηλορείτης'),
  (2520, 'Γράμμος'),
  (2637, 'Σμόλικας'),
  (OLYMPUS, 'Όλυμπος, πιο ψηλά στην Ελλάδα δεν έχει'),
  (3715, 'Teide, στην Τενερίφη'),
  (3967, 'Eiger'),
  (4478, 'Matterhorn'),
  (MONT_BLANC, 'Mont Blanc, πιο ψηλά στις Άλπεις δεν έχει'),
]
TRAILS = [(When(metres, 'weeks'), name) for metres, name in PEAKS]


def trails_today(life):
  metres = life.weeks
  number, what, line = _many(metres, 'μέτρο', 'μέτρα')
  note = _('Ένα για κάθε εβδομάδα ζωής, όλο ανηφόρα.')
  return Today(
    number,
    what,
    note,
    line,
    distances=_shares(
      metres,
      ('triangle-fill', 'Ο Όλυμπος', OLYMPUS),
      ('triangle-fill', 'Το Mont Blanc', MONT_BLANC),
      ('triangle-fill', 'Το Έβερεστ', EVEREST),
    ),
  )


###############################################################################
# Snow: the same metre for every week, downhill
###############################################################################
# In metres, from the start to the finish.
STREIF, LAUBERHORN, SARENNE = 3312, 4480, 16000
TURN = 360  # degrees: one for every week, in the air
TURNS = 8  # as many as there are before the Streif
SNOW = [
  *(
    (
      When(TURN * n, 'weeks'),
      partial(_count, '{n} στροφές στον αέρα', n) if n > 1 else 'Μια στροφή στον αέρα',
    )
    for n in range(1, TURNS + 1)
  ),
  (When(1924, 'weeks'), 'Chamonix 1924, οι πρώτοι χειμερινοί Ολυμπιακοί'),
  (When(1965, 'weeks'), '1965, το πρώτο snowboard: δύο σκι δεμένα μαζί'),
  (When(1998, 'weeks'), 'Nagano 1998, το snowboard στους Ολυμπιακούς'),
  (When(STREIF, 'weeks'), 'Η Streif στο Kitzbühel, από πάνω μέχρι κάτω'),
  (When(LAUBERHORN, 'weeks'), 'Το Lauberhorn στο Wengen, πιο μακριά κατάβαση δεν έχει'),
]


def snow_today(life):
  metres = life.weeks
  number, what, line = _many(metres, 'μέτρο', 'μέτρα')
  return Today(
    number,
    what,
    _('Ένα για κάθε εβδομάδα ζωής, όλο κατηφόρα.'),
    line,
    distances=_shares(
      metres,
      ('snow2', 'Η Streif', STREIF),
      ('snow2', 'Το Lauberhorn', LAUBERHORN),
      ('snow2', 'Η Sarenne', SARENNE),
    ),
  )


###############################################################################
# Bulldogs: dog years, and what a beer mat knows
###############################################################################
# Seven for each one of ours. They all have a birthday, so there is always one to drink to, and
# the blackboard of the club says whose is next (bulldogs.py). A birthday, and then that many
# days after it: the same seven days of every year.
DOG = 7
DOG_YEAR = 365.25 / DOG  # days
DOG_DAYS = tuple(round(n * DOG_YEAR) for n in range(DOG))
DOG_MARK = 25  # years of a dog, from one mark to the next
BEER = [
  (When(1516, 'weeks'), '1516, ο νόμος για την αγνή μπίρα'),
  (When(1759, 'weeks'), '1759, η χρονιά πάνω στην Guinness'),
  (When(1810, 'weeks'), '1810, το πρώτο Oktoberfest'),
  (When(1842, 'weeks'), '1842, η πρώτη pilsner'),
]


def _dog(number):
  """When a life comes to that many."""
  years, more = divmod(number, DOG)
  return When(years, 'years', DOG_DAYS[more])


def _dog_marks():
  years = range(DOG_MARK, MOST_YEARS * DOG + 1, DOG_MARK)
  return [*BEER, *((_dog(n), partial(_count, '{n} σκυλίσια χρόνια', n)) for n in years)]


def bulldogs_today(life):
  years = life.years * DOG
  years += sum(life.at(_dog(years + more)) <= life.now for more in range(1, DOG))
  number, what, line = _many(years, 'σκυλίσιος χρόνος', 'σκυλίσια χρόνια')
  days = (panta_rhei.to_local(life.at(_dog(years + 1))).date() - life.today).days
  note = 'Εφτά για κάθε δικό μας, άρα γενέθλια κάθε {n} μέρες. Τα επόμενα είναι σήμερα.'
  if days:
    note = 'Εφτά για κάθε δικό μας, άρα γενέθλια κάθε {n} μέρες. Τα επόμενα σε {days}.'
  note = _(note, n=int(DOG_YEAR), days=amount(days, 'days'))
  return Today(number, what, note, line)


###############################################################################
# Studio: a life on records, one after the other
###############################################################################
ALBUM = 45  # minutes, as many as fit on the two sides
ALBUMS = 100_000  # eight and a half years of them


def _studio_marks():
  albums = [
    (When(minutes, 'minutes'), partial(_count, '{n} δίσκοι', ALBUMS * times))
    for times, minutes in _steps(ALBUMS * ALBUM, 'minutes')
  ]
  return [
    *albums,
    (When(33, 'years', 122), '33⅓, όσες οι στροφές ενός δίσκου'),
    (When(45, 'years'), '45, όσες οι στροφές ενός single'),
    (When(78, 'years'), '78, όσες οι στροφές στο γραμμόφωνο'),
  ]


def studio_today(life):
  number, what, line = _many(life.whole('minutes') // ALBUM, 'δίσκος', 'δίσκοι')
  note = _('Σαράντα πέντε λεπτά ο καθένας, και κάποιος πρέπει να γυρίσει πλευρά.')
  return Today(number, what, note, line)


###############################################################################
# Warcraft III: experience for every week, food for every year
###############################################################################
# The experience a hero needs for level 2, 3... 10, and where the upkeep goes
# up (classic.battle.net).
LEVELS = (200, 500, 900, 1400, 2000, 2700, 3500, 4400, 5400)
LOW_UPKEEP, HIGH_UPKEEP, MOST_FOOD = 51, 81, 100
WARCRAFT = [
  (
    When(xp, 'weeks'),
    {6: 'Level 6, ανοίγει το ultimate', 10: 'Level 10, άλλο δεν έχει'}.get(
      level, 'Level %d' % level
    ),
  )
  for level, xp in enumerate(LEVELS, 2)
] + [
  (When(LOW_UPKEEP, 'years'), 'Low Upkeep, λιγότερο χρυσάφι'),
  (When(HIGH_UPKEEP, 'years'), 'High Upkeep, ακόμα λιγότερο χρυσάφι'),
  (When(12500, 'days'), 'Το χρυσάφι ενός ορυχείου'),
  (When(25000, 'days'), 'Το χρυσάφι δύο ορυχείων'),
]


def warcraft_today(life):
  level = 1 + sum(life.weeks >= xp for xp in LEVELS)
  number = 'Level %d' % level
  xp = num(life.weeks)
  if level <= len(LEVELS):
    xp += ' / %s' % num(LEVELS[level - 1])
  food = min(life.years, MOST_FOOD)
  upkeep = 'No' if food < LOW_UPKEEP else 'Low' if food < HIGH_UPKEEP else 'High'
  note = _(
    'Ένα XP για κάθε εβδομάδα ζωής, ένα food για κάθε χρόνο: {food}, {upkeep}.',
    food='%d/%d' % (food, MOST_FOOD),
    upkeep='%s Upkeep' % upkeep,
  )
  return Today(number, '%s XP' % xp, note, number)


###############################################################################
# Padel: a square metre for every week
###############################################################################
COURT = 200  # 20 by 10


def _padel_marks():
  courts = [
    (When(weeks, 'weeks'), partial(_count, '{n} γήπεδα', count) if count > 1 else 'Ένα γήπεδο')
    for count, weeks in _steps(COURT, 'weeks')
  ]
  return [
    *courts,
    (When(15, 'years'), '15-0'),
    (When(30, 'years'), '30-0'),
    (When(40, 'years'), '40-0'),
    (When(40, 'years', 40), '40-40, χρυσός πόντος'),
  ]


def padel_today(life):
  number, what, line = _many(life.weeks // COURT, 'γήπεδο', 'γήπεδα')
  note = _('Ένα τετραγωνικό για κάθε εβδομάδα ζωής. Το γήπεδο έχει {n}.', n=num(COURT))
  return Today(number, what, note, line)


###############################################################################
# Beach volley: a point for every year
###############################################################################
SETS = {
  21: 'Το πρώτο σετ',
  42: 'Το δεύτερο σετ και ο αγώνας',
  63: 'Το πρώτο σετ του επόμενου αγώνα',
  84: 'Δύο αγώνες, τέσσερα σετ',
}
BEACH_VOLLEY = [
  (When(years, 'years'), SETS.get(years, 'Αλλαγή πλευράς')) for years in range(7, MOST_YEARS, 7)
]


def beach_volley_today(life):
  number, what, line = _many(life.years, 'πόντος', 'πόντοι')
  note = _('Ένας για κάθε χρόνο ζωής. Τα σετ πάνε στους 21, οι πλευρές αλλάζουν κάθε 7.')
  return Today(number, what, note, line)


###############################################################################
# 3 on 3: one game after the other
###############################################################################
GAME = 10  # minutes
GAMES = 500_000  # nine and a half years of them


def _three_marks():
  games = [
    (When(minutes, 'minutes'), partial(_count, '{n} παιχνίδια', GAMES * times))
    for times, minutes in _steps(GAMES * GAME, 'minutes')
    # 20 million minutes are the 333,333 hours, and twenty minutes more.
    if minutes // 60 != 333333
  ]
  return [
    *games,
    (When(333333, 'hours'), '333 εναντίον 333'),
    (When(3333, 'days'), 'Μόνο τριάρια'),
    (When(33, 'years', 33), 'Μόνο τριάρια'),
    (When(3333, 'weeks'), 'Μόνο τριάρια'),
    (When(33333, 'days'), 'Μόνο τριάρια'),
  ]


def three_today(life):
  number, what, line = _many(life.whole('minutes') // GAME, 'παιχνίδι', 'παιχνίδια')
  return Today(number, what, _('Δέκα λεπτά το καθένα, το ένα πίσω από το άλλο.'), line)


###############################################################################
# All of them
###############################################################################
# {club: (its marks, what it makes of today)}. A new club in clubs.CLUBS needs
# one of these, and a look in panta-rhei.css.
WORLDS = {
  clubs.TENNIS: (TENNIS, tennis_today),
  clubs.POKER: (_poker_marks(), poker_today),
  clubs.CHESS: (CHESS, chess_today),
  clubs.AGENTS: (_agents_marks(), agents_today),
  clubs.MARATHON: (_marathon_marks(), marathon_today),
  clubs.CYCLING: (_km_marks(), cycling_today),
  clubs.TRAILS: (TRAILS, trails_today),
  clubs.SNOW: (SNOW, snow_today),
  clubs.BULLDOGS: (_dog_marks(), bulldogs_today),
  clubs.STUDIO: (_studio_marks(), studio_today),
  clubs.WARCRAFT: (WARCRAFT, warcraft_today),
  'padel': (_padel_marks(), padel_today),
  'beach-volley': (BEACH_VOLLEY, beach_volley_today),
  '3on3': (_three_marks(), three_today),
}


def _timed(life, key):
  """[(moment, when, note)] of a club's marks in this life, in order."""
  return sorted(((life.at(when), when, note) for when, note in WORLDS[key][0]), key=lambda m: m[0])


def _say(life, at, when, note):
  return Mark(at, at - life.now, _title(when), note() if callable(note) else _(note))


def _world(life, key):
  icon, name = CLUBS[key]
  marks = _timed(life, key)
  passed = [mark for mark in marks if mark[0] < life.midnight]
  coming = [mark for mark in marks if mark[0] >= life.tomorrow]
  reached = marks[len(passed) : len(marks) - len(coming)]
  share = 1
  if coming:
    since = (reached or passed or [(life.start,)])[-1][0]
    share = min(max((life.now - since) / (coming[0][0] - since), 0), 1)
  return World(
    key,
    icon,
    _(name),
    WORLDS[key][1](life),
    [_say(life, *mark) for mark in reached],
    [_say(life, *mark) for mark in reversed(passed[-SHOWN:])],
    [_say(life, *mark) for mark in coming[:SHOWN]],
    share,
  )


def _known(keys):
  return [key for key in clubs.KEYS if key in keys and key in WORLDS]


def of(born, keys, now):
  """The worlds of a member in these clubs, in club order."""
  life = Life(born, now)
  return [_world(life, key) for key in _known(keys)]


def front(born, keys, now):
  """The world a member's page opens on: the club whose number comes next, so
  it changes by itself over the years. None for a member in no club."""
  life = Life(born, now)
  soonest = None
  for key in _known(keys):
    coming = [at for at in (life.at(when) for when, _note in WORLDS[key][0]) if at >= life.midnight]
    if coming and (soonest is None or min(coming) < soonest[0]):
      soonest = (min(coming), key)
  return _world(life, soonest[1]) if soonest else None


def due(born, keys, day):
  """[(club, its name, mark)] that a life comes to on this Greek day."""
  life = Life(born, panta_rhei.midnight(day))
  found, told = [], set()
  for key in _known(keys):
    for mark in _world(life, key).reached:
      # A lap of the world is one, for the two clubs that count kilometres.
      if mark[2:] not in told:
        told.add(mark[2:])
        found.append((key, _(CLUBS[key][1]), mark))
  return found
