"""The years of the family (family.py), the latest first: the photos of each, and what
there is to remember in it.

Nobody has to write that down, the birthdays say it. The day somebody was born has a
place of its own, in its year and before the photos, and looks the way the news of it
went around at the time (NEWS). A round birthday is next to its year. The photos of a
birthday say whose it is, and the first of them is larger and has bunting on it.

Plain module: no App Engine imports. Tests in tests/family_years_test.py.
"""

from collections import namedtuple
from datetime import timedelta

import family_clock
import panta_rhei

# How everybody heard of a birth, and since which year. The looks are in
# family-years.css.
NEWS = ((0, 'telegram'), (1970, 'instant'), (2005, 'message'))


class Birthday(namedtuple('Birthday', 'person age')):
  """age: how old they became. On the day they were born that is 0."""

  __slots__ = ()

  @property
  def text(self):
    """The same in every language."""
    name = self.person.nickname
    return '🎂 %s, %d' % (name, self.age) if self.age else '👶 %s' % name

  @property
  def news(self):
    return [look for since, look in NEWS if since <= self.person.birthday.year][-1]


class Year(namedtuple('Year', 'year births round photos')):
  """births and round are Birthdays: who was born in it, and whose was a round one."""

  __slots__ = ()

  @property
  def text(self):
    return ' · '.join(one.text for one in self.births + self.round)


# is_first: of those of a birthday.
Photo = namedtuple('Photo', 'db birthdays is_first')


def by_year(photo_dbs, now):
  """[(year, photos)], the latest first; those nobody knows the year of are
  last, under None. A camera with its clock in the future doesn't know."""
  found = {}
  for db in photo_dbs:
    known = db.taken and db.taken <= now + timedelta(days=1)
    found.setdefault(db.taken.year if known else None, []).append(db)
  for dbs in found.values():
    # Of one with only its year nobody knows the day: after the rest of it.
    dbs.sort(key=lambda db: (not db.year_only, db.taken or db.created), reverse=True)
  return sorted(found.items(), key=lambda row: row[0] or 0, reverse=True)


def turned(person, year):
  """(the birthday they had that year, its day), or (None, None) before they were born."""
  age = year - person.birthday.year
  if age < 0:
    return None, None
  return Birthday(person, age), panta_rhei.anniversary(person.birthday, age)


def birthdays(day, people):
  """Of those it was the birthday of that day, the oldest first."""
  found = [turned(person, day.year) for person in people if person.birthday]
  whose = [birthday for birthday, its_day in found if its_day == day]
  return sorted(whose, key=lambda one: one.person.birthday)


def _photos(photo_dbs, people):
  """The latest first, as they come."""
  found, before = [], None
  for db in photo_dbs:
    day = None if db.year_only or not db.taken else db.taken.date()
    whose = birthdays(day, people) if day else []
    found.append(Photo(db, whose, bool(whose) and day != before))
    before = day
  return found


def _round(year, people, today):
  """The round birthdays of a year that have come, the oldest first."""
  found = [turned(person, year) for person in people if person.birthday]
  whose = [
    birthday
    for birthday, day in found
    if birthday and birthday.age and family_clock.is_round(birthday.age) and day <= today
  ]
  return sorted(whose, key=lambda one: one.person.birthday)


def history(photo_dbs, people, now):
  """The Years there is something in: a photo, or that somebody was born."""
  photos = dict(by_year(photo_dbs, now))
  births = {}
  for person in people:
    if person.birthday:
      births.setdefault(person.birthday.year, []).append(Birthday(person, 0))
  today = panta_rhei.to_local(now).date()
  return [
    Year(
      year,
      sorted(births.get(year, []), key=lambda one: one.person.birthday, reverse=True),
      _round(year, people, today) if year else [],
      _photos(photos.get(year, []), people if year else []),
    )
    for year in sorted(photos.keys() | births.keys(), key=lambda year: year or 0, reverse=True)
  ]
