"""Good morning for the small ones of a family (family.py). Every day at ten the phone of each
of them rings, with what is going on in the house: whose birthday it is, what has been drawn
since yesterday, how far Santa still is. A tap on it leads there.

It takes one tap to turn on, on the bell at the top of the page (site/family-morning.ts), and
it rings on the phone that was tapped. Whoever is too small to have an account hears it on the
phone of a parent who has tapped theirs (family.wakes()). On the day that they are 18 it stops
by itself.

There is always something in it. First what this day is, then what has changed since the
morning before, then what is near. On a day with nothing of all that there is something to do,
or something out of the pages about space and the generations (quiet()). On a Sunday a tap
leads to the box for their ideas (family_box.py).

Nobody writes any of it: it is worked out on the morning itself. The keeper sees what the next
one says, for each of them, and can have it ring on their own phone first.

Plain module: no App Engine imports. What sends them is in control/family_morning.py, and how
the bell looks in family-morning.css. Tests in tests/family_morning_test.py.
"""

from collections import namedtuple
from datetime import datetime
from datetime import time
from datetime import timedelta

import family_box
import family_cohorts
import family_midnight
import family_space
from i18n import format_number
from i18n import gettext as _
from i18n import plural
import panta_rhei

HOUR = time(10)  # in Greece
LASTS = timedelta(hours=10)  # a phone that is off until then doesn't say good morning any more
FEW, MOST = 2, 3  # things in one of them: more than that nobody reads on the front of a phone
NEAR = 7  # days: what comes after that isn't news yet
CHRISTMAS = (12, 25)
WEDNESDAY, FRIDAY, SATURDAY = 2, 4, 5

# title and body: as a phone shows them. to: where a tap leads, (the endpoint, its values and
# the part of the page).
Morning = namedtuple('Morning', 'title body to')
News = namedtuple('News', 'icon text to')

# A house on a morning. people: everybody in it. lives: {id: family_clock.Life}. ready: the
# ids of those with a card for the new year. uncles: {id of a small one: theirs, and their
# aunts}. has_film: there are photos for one. And since the morning before, came: who has rung
# the bell of the house for the first time, drawn: who has something new on the fridge, photos:
# how many there are. left: {id of a small one: how much of their patch isn't sewn yet}
# (family_patch.py).
House = namedtuple('House', 'people lives ready uncles has_film came drawn photos left')


def on(day):
  """When it is morning on that day, in naive UTC."""
  return panta_rhei.to_utc(datetime.combine(day, HOUR))


def next_day(now):
  """The day of the next one."""
  today = panta_rhei.to_local(now).date()
  return today if now < on(today) else today + timedelta(days=1)


def names(people, called=False):
  """'Ίρις, Μάρκος και Ζωή'. called: as they are said to them."""
  *first, last = [person.called if called else person.nickname for person in people]
  return _('{names} και {last}', names=', '.join(first), last=last) if first else last


def morning(kids, house, day):
  """What a phone says on that day to those who hear it there, one or more of them."""
  toy = house.lives[kids[0].id].toy
  icon, title = toy.figure if len(kids) == 1 and toy else '☀️', _('Καλημέρα, {names}!')
  party = [kid for kid in kids if _turns(kid, house, day)]
  if party:
    icon, title = '🎂', _('Χρόνια πολλά, {names}!')
  elif (day.month, day.day) == family_space.HERE:
    icon, title = '🎆', _('Καλή χρονιά, {names}!')
  elif (day.month, day.day) == CHRISTMAS:
    icon, title = '🎄', _('Καλά Χριστούγεννα, {names}!')
  found = [*_today(kids, party, house, day), *_since(kids, house), *_near(kids, house, day)]
  # Their birthday is enough.
  if len(found) < FEW and not party:
    found += quiet(kids, house, day)
  found = found[:MOST]
  return Morning(
    '%s %s' % (icon, title.format(names=names(party or kids, called=True))),
    '\n'.join('%s %s' % (one.icon, one.text) for one in found),
    found[0].to,
  )


###############################################################################
# What is going on
###############################################################################
def _home(part=''):
  return 'family', {}, part


def _room(kid):
  return 'family_life', {'username': kid.username}, ''


def _paper(kid, **values):
  return 'family_draw', {'username': kid.username, **values}, ''


def _marks(person, house, day):
  """What somebody comes to on a day (family_clock.Mark)."""
  life = house.lives.get(person.id)
  return [mark for mark in life.coming() if mark.day == day] if life else []


def _turns(person, house, day):
  """Whether it is their birthday."""
  return any(mark.unit == 'years' for mark in _marks(person, house, day))


def _coming(kids, one, mark, days):
  """'In 3 days: Alex, 10 years', or what it is to the only one who hears it."""
  when = (_('Σήμερα'), _('Αύριο'))[days] if days < 2 else _('Σε {n} μέρες', n=days)
  if [kid.id for kid in kids] != [one.id]:
    what = '%s, %s' % (one.nickname, mark.title)
  elif mark.unit == 'years':
    what = _('τα γενέθλιά σου!')
  elif mark.is_school:
    what = _('{what}!', what=mark.title)
  else:
    what = _('{number} ζωής!', number=mark.title)
  return News(mark.icon, '%s: %s' % (when, what), _home('ahead'))


def _today(kids, party, house, day):
  """What this day is: for them first, and then for the rest of the house."""
  inside = {kid.id for kid in kids}
  if party:
    age = house.lives[party[0].id].age
    yield News('🎉', _('Σήμερα γίνεσαι {n}!', n=age), _room(party[0]))
  if day.weekday() == family_box.SUNDAY and any(house.uncles.get(kid.id) for kid in kids):
    asks = family_box.asks(family_box.sparks(day)[0].key, day)
    yield News('💡', _('Το κουτί των ιδεών άνοιξε! {asks}', asks=asks), _home('box'))
  born = [one for one in house.people if one.id not in inside and _turns(one, house, day)]
  if born:
    text = _('Γενέθλια σήμερα: {names}. Πάρε τηλέφωνο ή φτιάξε μια ζωγραφιά!', names=names(born))
    yield News('🎂', text, _home('ahead'))
  yield from _new_year(kids, house, day)
  for one in sorted(house.people, key=lambda one: one.id not in inside):
    for mark in _marks(one, house, day):
      if mark.unit != 'years':
        yield _coming(kids, one, mark, 0)


def _new_year(kids, house, day):
  """Santa, and the cards that wait for midnight (family_midnight.py)."""
  at = on(day)
  santa, eve = family_space.santa(at), family_midnight.eve(at)
  if (day.month, day.day) == family_space.HERE:
    yield News('🎅', _('Ήρθε ο Άγιος Βασίλης!'), _home())
    if house.ready:
      yield News('💌', _('Οι κρυφές κάρτες άνοιξαν, και είναι στο ψυγείο!'), _home('fridge'))
    return
  if eve:
    yield _card(kids, house, eve.year, (panta_rhei.to_local(eve.at).date() - day).days)
  if santa and at >= santa.moon:
    yield News('🎅', _('Ο Άγιος Βασίλης μόλις πέρασε το φεγγάρι!'), _home())
  elif santa:
    text = _('Ο Άγιος Βασίλης έρχεται: {km} χιλιόμετρα ακόμα!', km=format_number(santa.km))
    yield News('🎅', text, _home())


def _card(kids, house, year, days):
  """Theirs for the new year. A tap leads to the paper, until each of them has made one."""
  waiting = [kid for kid in kids if kid.id not in house.ready]
  if days == 1:
    if waiting:
      text = _('Απόψε αλλάζει ο χρόνος! Η κρυφή κάρτα περιμένει ακόμα.')
    else:
      text = _('Οι κρυφές κάρτες ανοίγουν απόψε στις 12, μπροστά σε όλους!')
  elif waiting:
    text = _('Το {year} έρχεται σε {n} μέρες. Ώρα για την κρυφή κάρτα!', year=year, n=days)
  else:
    text = _('Το {year} έρχεται σε {n} μέρες, και η κρυφή κάρτα είναι έτοιμη!', year=year, n=days)
  if waiting:
    return News('🤫', text, _paper(waiting[0], card=1))
  return News('💌', text, _home('eve'))


def _since(kids, house):
  """What has changed since yesterday at ten, but for what they did themselves."""
  inside = {kid.id for kid in kids}
  came, drawn = (
    [one for one in some if one.id not in inside] for some in (house.came, house.drawn)
  )
  if came:
    text = _('Ντιν ντον! Μπήκε στο σπίτι: {names}', names=names(came))
    yield News('🔔', text, _home())
  if drawn:
    yield News('🖍️', _('Καινούρια ζωγραφιά: {names}', names=names(drawn)), _home('fridge'))
  if house.photos:
    text = plural(house.photos, 'Μία καινούρια φωτογραφία!', '{n} καινούριες φωτογραφίες!')
    yield News('📷', text.format(n=house.photos), _home('photos'))


def _near(kids, house, day):
  """The next thing in the house that is worth waiting for."""
  found = [
    (mark.at, one, mark)
    for one in house.people
    if one.id in house.lives
    for mark in house.lives[one.id].coming()
    if 0 < (mark.day - day).days <= NEAR and (mark.is_day or mark.is_big or one in kids)
  ]
  if found:
    _at, one, mark = min(found, key=lambda each: each[0])
    yield _coming(kids, one, mark, (mark.day - day).days)


###############################################################################
# On a day with no news
###############################################################################
def quiet(kids, house, day):
  """What is left of their mission, but not every day, something to do on three days of the week,
  and always something to know."""
  uncles = [one for one in house.uncles.get(kids[0].id, []) if one.call_url]
  sews = [kid for kid in kids if house.left.get(kid.id)]
  if sews and day.toordinal() % 2:
    n = house.left[sews[0].id]
    text = plural(
      n, 'Μία βελονιά ακόμα, και το σήμα είναι δικό σου!', 'Στο σήμα σου λείπουν {n} βελονιές!'
    )
    if len(kids) > 1:
      text = _('Το σήμα θέλει ακόμα βελονιές: {names}', names=names(sews))
    yield News('🧵', text.format(n=n), _home('mission'))
  if day.weekday() == WEDNESDAY:
    yield News('🖍️', _('Το ψυγείο θέλει μια καινούρια ζωγραφιά!'), _paper(kids[0]))
  elif day.weekday() == FRIDAY and uncles:
    # Another one every week.
    name = uncles[day.toordinal() // 7 % len(uncles)].nickname
    yield News('📞', _('Πάρε σήμερα ένα τηλέφωνο: {name}!', name=name), _room(kids[0]))
  elif day.weekday() == SATURDAY and house.has_film:
    text = _('Μαζέψτε τους όλους στον καναπέ, και παίξτε την ταινία μας!')
    yield News('🍿', text, _home('photos'))
  yield to_know(house, day)


def to_know(house, day):
  """One a day out of the other pages: how far everything is, who has been to space, and how
  the others in the house grew up. After weeks they start again."""
  turn, kind = divmod(day.toordinal(), 3)
  if kind == 0:
    far = [step for step in family_space.FAR if step.fact]
    step = far[turn % len(far)]
    return News('🪐', _said(step.title, step.fact), ('family_space_view', {}, 'far'))
  if kind == 1:
    rocket = family_space.ROCKETS[turn % len(family_space.ROCKETS)]
    return News('🚀', _said(rocket.name, rocket.text), ('family_space_view', {}, 'steps'))
  # Only those that somebody in the house is of: there is one to ask.
  here = [cohort for cohort, members in family_cohorts.members(house.people) if members]
  cohort = here[turn % len(here)]
  text = (cohort.win, cohort.why, cohort.power)[turn // len(here) % 3]
  return News(cohort.icon, _said(cohort.name, text), ('family_cohorts_view', {}, cohort.key))


def _said(title, text):
  return '%s: %s' % (_(title), _(text))
