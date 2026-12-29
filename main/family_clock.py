"""The clocks of the family (family.py): what everyone is coming to next, worked
out from their birthday and nothing else.

That is their next birthday, their next class at school, and the next round
number of their life: 1,000 days, 100,000 hours, a billion seconds. Round in tens and nothing cleverer, the
clubs keep their own numbers (worlds.py). The table is one for everyone and it
starts small, so the younger somebody is the more often there is something: a
baby has ten weeks and a million seconds, a grandmother a thousand months.

It all goes by the clock of Time Flies (panta_rhei.py). A round number comes on
its own second. A birthday is the whole day, so it comes at midnight, and so do
the months and the first day of a class.

On the page the family is a house with a floor for each generation, and each has
the wallpaper and the clock of its time: a pendulum, one with flaps, a radio
with red numbers, a phone. Whoever is under 18 has a clock of their own, a toy
that changes as they grow. What they pick for their room is on it too: the colour of
the walls, and their animal in place of who goes along the road (family_room.py).

No App Engine imports here; tests in tests/family_clock_test.py. Everybody has
an `id` and a `relation` (kin.py), and `lives` is {id: Life} of those whose
birthday is known.
"""

import calendar
from collections import namedtuple
from datetime import date
from datetime import datetime
from datetime import timedelta

import family_room
from i18n import gettext as _
import panta_rhei

MOST_YEARS = 120  # as far as the numbers go: past anybody a birthday can be of
GROWN = 18

# The looks are in family-clock.css. {the generation (kin.Relation.row): its look}
LOOKS = {-2: 'pendulum', -1: 'flaps', 0: 'radio', 1: 'phone'}
# From what age on, its look, and who goes towards what until the number comes. hue: the
# colour of its walls, when they have picked one. is_animal: so is who goes.
Toy = namedtuple('Toy', 'age look figure goal hue is_animal', defaults=('', False))
TOYS = (
  Toy(0, 'moon', '🐑', '🌙'),
  Toy(1, 'duck', '🐥', '🦆'),
  Toy(3, 'dino', '🦕', '🌴'),
  Toy(6, 'rocket', '🚀', '🪐'),
  Toy(10, 'pixel', '👾', '🏆'),
  Toy(13, 'neon', '🛹', '🎧'),
)


# The classes, by the age they turn in the year that each one starts: in Greece all who
# are born in the same year go through school together.
CLASSES = {
  4: 'Προνήπιο',
  5: 'Νήπιο',
  6: 'Α΄ Δημοτικού',
  7: 'Β΄ Δημοτικού',
  8: 'Γ΄ Δημοτικού',
  9: 'Δ΄ Δημοτικού',
  10: 'Ε΄ Δημοτικού',
  11: 'ΣΤ΄ Δημοτικού',
  12: 'Α΄ Γυμνασίου',
  13: 'Β΄ Γυμνασίου',
  14: 'Γ΄ Γυμνασίου',
  15: 'Α΄ Λυκείου',
  16: 'Β΄ Λυκείου',
  17: 'Γ΄ Λυκείου',
}
# Where each school starts. That day is more than one more class.
SCHOOLS = {
  4: 'Πρώτη μέρα στο νηπιαγωγείο',
  6: 'Πρώτη μέρα στο σχολείο',
  12: 'Πρώτη μέρα στο γυμνάσιο',
  15: 'Πρώτη μέρα στο λύκειο',
}
LAST_DAY = 6, 15  # of June: from then until September nobody is in a class


def school_of(number):
  """Which of these a class is in."""
  return max(first for first in SCHOOLS if first <= number)


def first_bell(year):
  """The day the schools open, 11 September or the Monday after it."""
  day = date(year, 9, 11)
  return day + timedelta(days=7 - day.weekday() if day.weekday() > 4 else 0)


def next_bell(today):
  """The next time they open, which may be today."""
  bell = first_bell(today.year)
  return bell if today <= bell else first_bell(today.year + 1)


###############################################################################
# The numbers of a life
###############################################################################
def _on(first, step, unit):
  """From there on every step, for as long as a life may be."""
  most = panta_rhei.YEAR * MOST_YEARS / panta_rhei.BY_KEY[unit].seconds
  return range(first, int(most) + 1, step)


MILLION = 10**6
NUMBERS = {
  'years': range(1, MOST_YEARS + 1),
  # The first ones are the birthdays of a baby. Twelve of them make a year.
  'months': (*range(1, 12), 50, *(n for n in _on(100, 100, 'months') if n % 12)),
  'weeks': (*range(10, 60, 10), *range(100, 1000, 100), *_on(1000, 500, 'weeks')),
  'days': (*range(100, 1000, 100), *_on(1000, 1000, 'days')),
  'hours': (1000, 5000, *range(10_000, 100_000, 10_000), *_on(100_000, 100_000, 'hours')),
  'minutes': (*range(MILLION, 10 * MILLION, MILLION), *_on(10 * MILLION, 10 * MILLION, 'minutes')),
  'seconds': (
    *(MILLION, 10 * MILLION, 50 * MILLION),
    *range(100 * MILLION, 1000 * MILLION, 100 * MILLION),
    *_on(1000 * MILLION, 500 * MILLION, 'seconds'),
  ),
}


def age_on(birthday, day):
  years = day.year - birthday.year
  return years - (panta_rhei.anniversary(birthday, years) > day)


def is_round(age):
  """Every tenth birthday, and the one that makes a grown-up."""
  return age % 10 == 0 or age == GROWN


class Mark(namedtuple('Mark', 'at number unit')):
  """A moment a life comes to."""

  __slots__ = ()

  @property
  def title(self):
    """'1.000 μέρες', in the language of the moment."""
    if self.is_school:
      return _(SCHOOLS[self.number]) if self.number in SCHOOLS else self.grade
    return panta_rhei.amount(self.number, self.unit)

  @property
  def grade(self):
    """'Ε΄ Δημοτικού': the class that starts with it."""
    return _(CLASSES[self.number])

  @property
  def day(self):
    return panta_rhei.to_local(self.at).date()

  @property
  def is_birthday(self):
    return self.unit == 'years' or (self.unit == 'months' and self.number < 12)

  @property
  def is_school(self):
    return self.unit == 'school'

  @property
  def is_day(self):
    """It is the whole day, and not a moment of it."""
    return self.is_birthday or self.is_school

  @property
  def is_big(self):
    """A one with zeros behind it, and the round birthdays."""
    if self.unit == 'years':
      return is_round(self.number)
    return not self.is_day and self.number in POWERS

  @property
  def icon(self):
    if self.is_birthday:
      return '🎂' if self.unit == 'years' else '🧁'
    return '🎒' if self.is_school else '🎯'

  @property
  def goal(self):
    """What a small one is on the way to. None for a number: to that of their toy."""
    return '🏫' if self.is_school else self.icon if self.is_birthday else None


POWERS = {10**n for n in range(1, 11)}


def _rounder(mark):
  """1,000 weeks are 7,000 days, to the second: the smallest of these stays."""
  return mark.number not in POWERS, len(str(mark.number).rstrip('0')), mark.number


def months_later(day, months):
  """The same day of a later month, or the last one it has."""
  years, month = divmod(day.month - 1 + months, 12)
  year, month = day.year + years, month + 1
  return day.replace(year=year, month=month, day=min(day.day, calendar.monthrange(year, month)[1]))


class Life:
  """hour is that of their birth, in Greek time. None is noon, so that nothing
  is more than half a day off. hue and animal: what a small one has picked."""

  def __init__(self, birthday, hour, now, hue='', animal=''):
    self.birthday = birthday
    self.hour = hour
    self.now = now
    self.hue = hue
    self.animal = animal
    self.start = panta_rhei.to_utc(
      datetime.combine(birthday, panta_rhei.NOON if hour is None else hour)
    )
    self.today = panta_rhei.to_local(now).date()
    self.midnight = panta_rhei.midnight(self.today)
    found = {}
    for unit, numbers in NUMBERS.items():
      for number in numbers:
        mark = Mark(self.at(number, unit), number, unit)
        found[mark.at] = min(mark, found.get(mark.at, mark), key=_rounder)
    # On a birthday as well: these two are both there.
    schools = [Mark(self.at(age, 'school'), age, 'school') for age in CLASSES]
    self.marks = sorted([*found.values(), *schools], key=lambda mark: mark.at)

  def at(self, number, unit):
    if unit == 'years':
      return panta_rhei.midnight(panta_rhei.anniversary(self.birthday, number))
    if unit == 'months':
      return panta_rhei.midnight(months_later(self.birthday, number))
    if unit == 'school':
      return panta_rhei.midnight(first_bell(self.birthday.year + number))
    return self.start + timedelta(seconds=number * panta_rhei.BY_KEY[unit].seconds)

  @property
  def age(self):
    return age_on(self.birthday, self.today)

  @property
  def toy(self):
    """None for the grown-ups."""
    if self.age >= GROWN:
      return None
    toy = [toy for toy in TOYS if toy.age <= max(self.age, 0)][-1]
    if self.hue in family_room.CRAYONS:
      toy = toy._replace(hue=self.hue)
    if self.animal in family_room.ANIMALS:
      goal = family_room.ANIMALS[self.animal]
      toy = toy._replace(figure=self.animal, goal=goal, is_animal=True)
    return toy

  def coming(self):
    """From today on: what came earlier today has the rest of the day."""
    return [mark for mark in self.marks if mark.at >= self.midnight]

  @property
  def school(self):
    """When their next class starts, or None."""
    return next((mark for mark in self.coming() if mark.is_school), None)

  @property
  def starts_soon(self):
    """It is the very next time the schools open."""
    return bool(self.school) and self.school.day == next_bell(self.today)

  @property
  def grade(self):
    """When the class they are in now has started. None in the summer, and for whoever
    is too small for school or done with it."""
    started = [mark for mark in self.marks if mark.is_school and mark.day <= self.today]
    if started and self.today <= date(started[-1].day.year + 1, *LAST_DAY):
      return started[-1]
    return None

  @property
  def grades(self):
    """All the classes of the school they are at, or in the summer of the one they go to."""
    at = self.grade or (self.school if self.starts_soon else None)
    return [
      mark
      for mark in self.marks
      if at and mark.is_school and school_of(mark.number) == school_of(at.number)
    ]

  def nearest(self, most):
    """The next few, and besides them their next class, when it is that close."""
    marks = [mark for mark in self.coming() if not mark.is_school][:most]
    return [*marks, self.school] if self.starts_soon else marks

  def passed(self):
    """The latest first."""
    return [mark for mark in reversed(self.marks) if mark.at < self.midnight]


def picked(marks, most=8):
  """The first few of these, for a list. Of the birthdays only the nearest and
  the big ones: the rest anybody can count."""
  years = [mark for mark in marks if mark.unit == 'years']
  return [mark for mark in marks if mark not in years[1:] or mark.is_big][:most]


###############################################################################
# The clocks and the timeline
###############################################################################
# people are those the mark is for: twins come to everything together. share is
# how much of the way from the last mark to this one is behind.
Clock = namedtuple('Clock', 'mark people left reached share')
Floor = namedtuple('Floor', 'look people clock small')
Small = namedtuple('Small', 'person toy clock')
EACH = 3  # as many marks of one person as the timeline has room for, and their next class


def _ahead(people, lives, pick):
  """[(mark, people)] in order, of the marks that `pick` takes out of each life."""
  found = {}
  for person in people:
    for mark in pick(lives[person.id]) if person.id in lives else ():
      found.setdefault(mark, []).append(person)
  return sorted(found.items(), key=lambda item: item[0].at)


def clock(people, lives):
  """What these are waiting for: whatever comes first to any of them. None when
  no birthday is known."""
  ahead = _ahead(people, lives, lambda life: life.coming()[:1])
  if not ahead:
    return None
  mark, whose = ahead[0]
  life = lives[whose[0].id]
  since = max([life.start, *(one.at for one in life.marks if one.at < mark.at)])
  share = min(max((life.now - since) / (mark.at - since), 0), 1)
  return Clock(mark, whose, mark.at - life.now, mark.at <= life.now, share)


def floors(rows, lives):
  """The house, a floor for each row of family.generations(). The grown-ups of a
  floor share its clock, and each of the small ones has their own."""
  house = []
  for row in rows:
    grown, small = [], []
    for person in row:
      toy = lives[person.id].toy if person.id in lives else None
      if toy:
        small.append(Small(person, toy, clock([person], lives)))
      else:
        grown.append(person)
    house.append(Floor(LOOKS[row[0].relation.row], grown, clock(grown, lives), small))
  return house


def timeline(people, lives, most=12):
  """[(year, [(mark, people)])] of what is coming to all of them together. Only
  the next few of each: a baby has something every other week."""
  found = {}
  for mark, whose in _ahead(people, lives, lambda life: life.nearest(EACH))[:most]:
    found.setdefault(mark.day.year, []).append((mark, whose))
  return list(found.items())
