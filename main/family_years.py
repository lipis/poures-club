"""The years of the family (family.py), the latest first: the photos of each, and what
there is to remember in it.

Most of that nobody has to write down, the birthdays say it. The day somebody was born has a
place of its own, in its year and before the photos, and looks the way the news of it
went around at the time (NEWS). A round birthday is next to its year. The photos of a
birthday say whose it is, and the first of them is larger and has bunting on it.

What no birthday knows is a big day (model.FamilyDay), which the keeper writes in one line: what
happened, when, and to whom. It is a page of an album in the middle of its year, and all the
photos of that day go on it by themselves, now and whenever they come in. In the film it says
its name before them, as a year does.

Plain module: no App Engine imports. Tests in tests/family_years_test.py.
"""

from collections import namedtuple
from datetime import timedelta
import itertools
import re

import family_clock
import panta_rhei

# How everybody heard of a birth, and since which year. The looks are in
# family-years.css.
NEWS = ((0, 'telegram'), (1970, 'instant'), (2005, 'message'))

# A party goes on after midnight: until then it is still the evening of the day before.
MORNING = timedelta(hours=6)

# The emoji that a line starts with, whole: with its colour, the two letters of a flag, and
# all that is joined to it.
_ONE = (
  '(?:[\U0001f1e6-\U0001f1ff]{2}|[0-9#*]\ufe0f?\u20e3'
  '|[\u203c\u2049\u2122\u2139\u2190-\u21ff\u2300-\u23ff\u2460-\u24ff\u25a0-\u27bf\u2900-\u297f'
  '\u2b00-\u2bff\u3030\u303d\u3297\u3299\U0001f000-\U0001faff]'
  '[\ufe0f\U0001f3fb-\U0001f3ff\U000e0020-\U000e007f]*)'
)
EMOJI = re.compile(r'\s*(%s(?:\u200d%s)*)\s*' % (_ONE, _ONE))
STICKER = '⭐'  # when it starts with none
EVERYBODY = 'all'  # whose it is, when it is no one person's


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


class Day(namedtuple('Day', 'db person age photos also', defaults=('',))):
  """A big day. person: whoever it happened to, or None, and how old they were, when anybody
  knows. photos: what there is of it. also: what the film has to say there of the year too."""

  __slots__ = ()

  @property
  def sticker(self):
    found = EMOJI.match(self.db.text)
    return found.group(1) if found else STICKER

  @property
  def title(self):
    """The line without its sticker."""
    return EMOJI.sub('', self.db.text, count=1) if EMOJI.match(self.db.text) else self.db.text

  @property
  def text(self):
    return ('%s %s' % (self.sticker, self.title)).strip()

  @property
  def who(self):
    """The same in every language."""
    if not self.person:
      return ''
    return '%s, %d' % (self.person.nickname, self.age) if self.age else self.person.nickname


class Year(namedtuple('Year', 'year births round rows')):
  """births and round are Birthdays: who was born in it, and whose was a round one. rows: its
  Photos, the latest first, and among them each Day with those of its own."""

  __slots__ = ()

  @property
  def photos(self):
    """All of them, in the order of the page."""
    return [one for row in self.rows for one in (row.photos if isinstance(row, Day) else [row])]

  @property
  def parts(self):
    """What there is in it from the top, as rows that go together. A Day with photos is alone,
    as it has the whole width, so that what is over it on the page is later, and what is under
    it earlier."""
    alone = lambda row: id(row) if isinstance(row, Day) and row.photos else None
    return [[*rows] for _alone, rows in itertools.groupby([*self.births, *self.rows], alone)]

  @property
  def text(self):
    """What the film says under the year. A big day with photos says it itself."""
    alone = [row for row in self.rows if isinstance(row, Day) and not row.photos]
    return ' · '.join(one.text for one in self.births + self.round + alone[::-1])


# is_first: of those of a birthday. names_year: the film says the year before it, if it isn't
# in there already.
Photo = namedtuple('Photo', 'db birthdays is_first names_year', defaults=(False,))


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


def evening(photo_db):
  """The day that a photo is of, or None when nobody knows."""
  if photo_db.year_only or not photo_db.taken:
    return None
  return (photo_db.taken - (MORNING if photo_db.taken_hour else timedelta())).date()


def _rows(photos, day_dbs, people):
  """The photos of a year with its big days among them, each where it belongs."""
  days = sorted(day_dbs, key=lambda db: (db.day, db.created), reverse=True)
  # With two on the same day the photos are of the first that was written.
  theirs, loose = {db.day: [] for db in days}, []
  for photo in photos:
    of = evening(photo.db)
    if of and of not in theirs:
      of = photo.db.taken.date()  # it is what happened after midnight
    theirs.get(of, loose).append(photo)
  first = {db.day: db for db in days}
  ahead = [_day(db, theirs[db.day] if first[db.day] is db else [], people) for db in days]
  rows = []
  for photo in loose:
    of = evening(photo.db)
    while ahead and (not of or ahead[0].db.day > of):
      rows.append(ahead.pop(0))
    rows.append(photo)
  return rows + ahead


def _day(db, photos, people):
  person = next((one for one in people if str(one.id) == db.whose), None)
  born = person and person.birthday
  age = family_clock.age_on(born, db.day) if born and born <= db.day else None
  return Day(db, person, age, photos)


def _named(rows, text):
  """The same, with what the film says before each photo. It goes from the oldest to the latest,
  and it doesn't come back to say a year whose big day has just said its date, unless there is
  more to say of it (text). When all there is are big days, the first of them says that."""
  found, names, told = [], True, not text
  for row in reversed(rows):
    if isinstance(row, Day):
      if row.photos:
        names = not told
    else:
      row, told = row._replace(names_year=names), True
    found.append(row)
  first = next((n for n, row in enumerate(found) if isinstance(row, Day) and row.photos), None)
  if not told and first is not None:
    found[first] = found[first]._replace(also=text)
  return found[::-1]


def _round(year, people, today):
  """The round birthdays of a year that have come, the oldest first."""
  found = [turned(person, year) for person in people if person.birthday]
  whose = [
    birthday
    for birthday, day in found
    if birthday and birthday.age and family_clock.is_round(birthday.age) and day <= today
  ]
  return sorted(whose, key=lambda one: one.person.birthday)


def history(photo_dbs, people, now, day_dbs=()):
  """The Years there is something in: a photo, a big day, or that somebody was born."""
  photos = dict(by_year(photo_dbs, now))
  births, days = {}, {}
  for person in people:
    if person.birthday:
      births.setdefault(person.birthday.year, []).append(Birthday(person, 0))
  for db in day_dbs:
    days.setdefault(db.day.year, []).append(db)
  today = panta_rhei.to_local(now).date()
  found = []
  for year in sorted({*photos, *births, *days}, key=lambda year: year or 0, reverse=True):
    one = Year(
      year,
      sorted(births.get(year, []), key=lambda one: one.person.birthday, reverse=True),
      _round(year, people, today) if year else [],
      _rows(_photos(photos.get(year, []), people if year else []), days.get(year, []), people),
    )
    found.append(one._replace(rows=_named(one.rows, one.text)) if year else one)
  return found
