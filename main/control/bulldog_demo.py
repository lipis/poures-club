"""The Bulldogs with made-up regulars (control/bulldog.py), to try every tap of theirs: for
whoever runs the club and the admins, who find it on the page of the club.

The regulars are potatoes, each one cooked another way, and the pub is theirs. What they have
been to is written again every day, so there is always something on tonight. Whatever is tapped
stays in the session of whoever taps it, for the day: nothing is saved, and nobody hears of
anything."""

from datetime import datetime
from datetime import time
from datetime import timedelta
import functools

import flask
from google.appengine.ext import ndb

import auth
import bulldogs
from i18n import gettext as _
import model
import packs
import worlds

from main import app
from .bulldog import Room
from .bulldog import page
from .bulldog import tapped_or_400
from .summit import can_read

SAID = 'bulldogs-demo'  # in the session: {'on': the day, 'pages': {a page: what is on it}}
KEPT = 8  # pages of the book at most: a session is a cookie, and a small one
MINE = 0  # in there it is whoever is looking

KEPT_PACKS = 3  # and the groups, and the last-minute ones: they are short
FOR_DAYS = 80  # how long they have been there

POTATO = 'potato-'  # and a number: the key of a regular. Those of the accounts are numbers.

# The regulars: their number, their name and what they wear (macro/potato.html).
CREW = (
  (1, 'Τηγανητή', 'bulldogs'),
  (2, 'Φούρνου', 'maitre'),
  (3, 'Κροκέτα', 'tennis'),
  (4, 'Πουρές', 'beach-volley'),
  (5, 'Γιαχνί', 'marathon'),
  (6, 'Τσιπς', '3on3'),
  (7, 'Νιόκι', 'foodie'),
  (8, 'Γκρατέν', 'cycling'),
  (9, 'Ψητή', 'bus'),
)
BIRTHDAYS = {3: 2, 7: 5}  # days from tonight
DOG_BIRTHDAYS = {8: 3, 5: -4}  # one of the seven that they have as a dog, days from tonight too
FAMOUS = 3  # whose name our own drink has there

DISHES = """Burgers
Διπλό, με τηγανητές μέσα
Τριπλό, με τηγανητές αντί για ψωμί
Κροκέτα burger
Της παρέας, κόβεται στα εννιά

Brunch
Αυγά με πατάτες
Πατάτες με αυγά
Πανκέικ από πουρέ

Πιάτα
Πουρές με τη σάλτσα της γιαγιάς
Πατατοσαλάτα, για όσους προσέχουν"""

# What is on: (days from tonight, the hour, what, why, who is in).
AHEAD = (
  (0, time(21, 0), '', '', (1, 2, 3, 5, 6, 8)),
  (2, time(20, 30), '', '', (6, 3, 1)),
  (16, time(21, 0), 'meeting', 'Ποιος κερνάει την επόμενη φορά', (4, 9)),
)
# And what was: (days ago, what, why, the back of its mat, who was there). By now there is
# somebody on every level: one is new there, one has graduated, and whoever is looking is close.
BEFORE = (
  (4, '', '', 'Τελευταίοι φύγαμε. Πάλι.', (1, 3, 5, 6)),
  (9, 'party', 'Κερδίσαμε στο τένις', '', (MINE, 1, 2, 3, 4, 6, 8)),
  (14, 'meeting', 'Ποιος χρωστάει γύρο', 'Δεν βγήκε απόφαση. Μόνο οι μπίρες.', (MINE, 2, 4, 5, 8)),
  (20, '', 'Έβρεχε', '', (MINE, 1, 6)),
  (27, 'party', '', '', (MINE, 1, 2, 3, 5, 6, 8)),
  (33, 'beers', '', 'Ο σκύλος έμεινε μέχρι το τέλος.', (MINE, 1, 3, 4)),
  (41, '', 'Χάσαμε στο τένις', '', (3, 6, 7, 1)),
  (48, 'meeting', '', 'Το επόμενο θα έχει και θέμα.', (MINE, 2, 5, 1)),
  (55, '', '', '', (1, 7)),
  (62, '', '', '', (6, 1, 3)),
  (69, 'party', '', '', (MINE, 1, 2, 5)),
  (76, '', '', 'Η πρώτη πρώτη. Κανείς δεν θυμάται το τέλος.', (MINE, 1, 3)),
)

# The same for the small door: (days from tonight, which of bulldogs.DOORS, the hour, who is
# in), and (days ago, which, the hour, why, the back of its mat, who was there).
HUNGRY = (
  (0, bulldogs.FOOD, time(20, 0), (2, 3, 5)),
  (0, bulldogs.COFFEE, time(11, 0), (4, 8)),
  (3, bulldogs.BRUNCH, time(12, 0), (7, 4, 9, 1)),
  (4, bulldogs.WORK, time(10, 0), (9, 2)),
)
FULL = (
  (6, bulldogs.BRUNCH, time(12, 0), '', 'Η Τηγανητή δεν ήρθε. Ήταν στο μενού.', (7, MINE, 4, 8)),
  (23, bulldogs.FOOD, time(20, 0), 'Χάσαμε στοίχημα', '', (MINE, 2, 3, 5, 6)),
  (37, bulldogs.BRUNCH, time(14, 30), '', 'Μια σαλάτα στη μέση. Εκεί έμεινε.', (4, MINE, 9)),
)

# The groups: (days from tonight, their name, the hour, who is in them).
PACKS = (
  (2, 'Η αγέλη του φούρνου', time(20, 30), (1, MINE, 3, 6, 2)),
  (5, 'Οι καλοψημένοι', time(20, 0), (4, 5, 8, MINE, 7)),
)


class Regular:
  """One of the regulars, with as much of a member as the page asks of them."""

  active, admin, outsider, founder = True, False, False, False
  username, owns, birthday = None, (), None
  next_birthday = model.User.next_birthday
  open_clubs = property(lambda self: self.owns)  # the demo has no training

  def __init__(self, key, name, dress='', **more):
    self.key, self.nickname, self.name, self.dress = key, name, name, dress
    vars(self).update(more)

  def club_tags_keys(self):
    return [bulldogs.CLUB]


def key_of(number):
  return ndb.Key(model.User, POTATO + str(number))


class Script(bulldogs.Book):
  """The book of the demo: the pages that are made up every day, and over them the ones that
  whoever is looking has written on."""

  def __init__(self, me_key, now):
    self.me_key, self.now, self.day = me_key, now, bulldogs.tonight(now)
    self.pages = {}
    for days, at, what, why, who in AHEAD:
      self.make_up(days, at, who, what=what, why=_(why) if why else '')
    for days, what, why, note, who in BEFORE:
      words = {'why': _(why) if why else '', 'note': _(note) if note else ''}
      self.make_up(-days, bulldogs.OPENS, who, what=what, **words)
    for days, door, at, who in HUNGRY:
      self.make_up(days, at, who, door=door)
    for days, door, at, why, note, who in FULL:
      words = {'why': _(why) if why else '', 'note': _(note) if note else ''}
      self.make_up(-days, at, who, door=door, **words)
    self.make_up_packs()
    said = flask.session.get(SAID) or {}
    said = said if said.get('on') == self.day.isoformat() else {}
    self.said, self.said_packs = said.get('pages', {}), said.get('packs', {})
    self.said_meetups = said.get('meetups', {})
    self.private = {1: self.make_up_meetup()}
    for number, line in self.said_meetups.items():
      self.private[int(number)] = self.read_meetup(int(number), line)
    for number, line in self.said_packs.items():
      self.by_number[int(number)] = self.read_pack(int(number), line)
    for page_id, line in self.said.items():
      self.pages[page_id] = self.read(page_id, line)

  def who(self, number):
    return key_of(number) if number else self.me_key

  def number(self, key):
    if not key:
      return None
    return MINE if key == self.me_key else int(key.id().removeprefix(POTATO))

  def make_up(self, days, at, who, door=bulldogs.PUB, **words):
    day = self.day + timedelta(days=days)
    start = bulldogs.to_utc(datetime.combine(day, at))
    self.pages[bulldogs.page_of(day, door)] = model.Evening(
      key=bulldogs.key_of(day, door),
      user_key=self.who(who[0]),
      starts_at=start,
      going_keys=[self.who(number) for number in who],
      created=min(start, self.now) - timedelta(days=1),
      **words,
    )

  def write_down(self, evening_db):
    return [
      self.number(evening_db.user_key),
      evening_db.starts_at.isoformat(timespec='minutes'),
      evening_db.created.isoformat(timespec='seconds'),
      evening_db.what,
      evening_db.why,
      evening_db.note,
      [self.number(key) for key in evening_db.going_keys],
      self.number(evening_db.off_key),
      [key.id() for key in evening_db.pack_keys],
    ]

  def read(self, page_id, line):
    """None is a page that was torn out."""
    if not line:
      return None
    by, starts_at, created, what, why, note, going, off, *ours = line
    return model.Evening(
      key=bulldogs.key_of(*bulldogs.read_page(page_id)),
      user_key=self.who(by),
      starts_at=datetime.fromisoformat(starts_at),
      created=datetime.fromisoformat(created),
      what=what,
      why=why,
      note=note,
      going_keys=[self.who(number) for number in going],
      off_key=None if off is None else self.who(off),
      pack_keys=[ndb.Key(model.Pack, number) for number in (ours[0] if ours else ())],
    )

  def save(self, page_id, line):
    self.said.pop(page_id, None)  # the last one that they wrote on goes last
    self.said[page_id] = line
    self.pages[page_id] = self.read(page_id, line)
    self.keep()

  def keep(self):
    flask.session[SAID] = {
      'on': self.day.isoformat(),
      'pages': dict(list(self.said.items())[-KEPT:]),
      'packs': dict(list(self.said_packs.items())[-KEPT_PACKS:]),
      'meetups': dict(list(self.said_meetups.items())[-KEPT_PACKS:]),
    }

  def make_up_packs(self):
    """Two groups: one has its night the day after tomorrow, and the other one is voting."""
    self.by_number = {}
    for number, (days, name, at, who) in enumerate(PACKS, 1):
      weekday = (self.day + timedelta(days=days)).weekday()
      crew_keys = [self.who(one) for one in who]
      self.by_number[number] = pack_db = model.Pack(
        key=ndb.Key(model.Pack, number),
        user_key=crew_keys[0],
        name=_(name),
        weekday=weekday,
        at=at,
        crew_keys=crew_keys,
        crew_since=[self.day - timedelta(days=FOR_DAYS)] * len(crew_keys),
      )
      for evening_db in self.pages.values():
        theirs = number == 1 or bulldogs.day_of(evening_db).weekday() == weekday
        if theirs and bulldogs.is_beers(evening_db):
          evening_db.pack_keys.append(pack_db.key)
    pack_db.populate(
      idea={'at': '21:30'},
      idea_key=crew_keys[0],
      idea_at=(self.now - timedelta(days=2)).replace(microsecond=0),
      yes_keys=crew_keys[:2],
      no_keys=crew_keys[2:3],
    )

  def write_pack(self, pack_db):
    numbers = lambda keys: [self.number(key) for key in keys]
    return [
      self.number(pack_db.user_key),
      pack_db.name,
      pack_db.weekday,
      packs.text(pack_db.at),
      numbers(pack_db.crew_keys),
      [(self.day - day).days for day in pack_db.crew_since],
      pack_db.idea,
      self.number(pack_db.idea_key),
      packs.stamp(pack_db),
      numbers(pack_db.yes_keys),
      numbers(pack_db.no_keys),
    ]

  def read_pack(self, number, line):
    by, name, weekday, at, crew, since, idea, idea_by, idea_at, yes, no = line
    whom = lambda numbers: [self.who(one) for one in numbers]
    return model.Pack(
      key=ndb.Key(model.Pack, number),
      user_key=self.who(by),
      name=name,
      weekday=weekday,
      at=datetime.strptime(at, '%H:%M').time(),
      crew_keys=whom(crew),
      crew_since=[self.day - timedelta(days=days) for days in since],
      idea=idea,
      idea_key=None if idea_by is None else self.who(idea_by),
      idea_at=datetime.fromisoformat(idea_at) if idea_at else None,
      yes_keys=whom(yes),
      no_keys=whom(no),
    )

  def make_up_meetup(self):
    """One that is on since a while ago, for whoever is looking."""
    return model.Meetup(
      key=ndb.Key(model.Meetup, 1),
      user_key=key_of(7),
      starts_at=self.now - timedelta(minutes=20),
      why=_('Περίσσεψε τραπέζι'),
      invited_keys=[self.me_key, key_of(2), key_of(9)],
      here_keys=[key_of(7), key_of(9)],
      created=self.now - timedelta(minutes=20),
    )

  def write_meetup(self, meetup_db):
    return [
      self.number(meetup_db.user_key),
      meetup_db.starts_at.isoformat(timespec='seconds'),
      meetup_db.created.isoformat(timespec='seconds'),
      meetup_db.why,
      [self.number(key) for key in meetup_db.invited_keys],
      [self.number(key) for key in meetup_db.here_keys],
      meetup_db.off_at.isoformat(timespec='seconds') if meetup_db.off_at else None,
    ]

  def read_meetup(self, number, line):
    by, starts_at, created, why, invited, here, off_at = line
    return model.Meetup(
      key=ndb.Key(model.Meetup, number),
      user_key=self.who(by),
      starts_at=datetime.fromisoformat(starts_at),
      created=datetime.fromisoformat(created),
      why=why,
      invited_keys=[self.who(one) for one in invited],
      here_keys=[self.who(one) for one in here],
      off_at=datetime.fromisoformat(off_at) if off_at else None,
    )

  def meetups(self, now):
    return list(self.private.values())

  def meetup(self, meetup_id):
    return self.private.get(meetup_id)

  def put_meetup(self, meetup_db):
    number = meetup_db.key.id() if meetup_db.key else max(self.private) + 1
    meetup_db.key = ndb.Key(model.Meetup, number)
    self.said_meetups.pop(str(number), None)
    self.said_meetups[str(number)] = self.write_meetup(meetup_db)
    self.private[number] = meetup_db
    self.keep()

  def packs(self):
    return list(self.by_number.values())

  def pack(self, pack_id):
    return self.by_number.get(pack_id)

  def put_pack(self, pack_db):
    number = pack_db.key.id() if pack_db.key else max(self.by_number) + 1
    pack_db.key = ndb.Key(model.Pack, number)
    self.said_packs.pop(str(number), None)
    self.said_packs[str(number)] = self.write_pack(pack_db)
    self.by_number[number] = pack_db
    self.keep()

  def get(self, day, door=bulldogs.PUB):
    return self.pages.get(bulldogs.page_of(day, door))

  def put(self, evening_db):
    self.save(evening_db.key.id(), self.write_down(evening_db))

  def drop(self, evening_db):
    self.save(evening_db.key.id(), None)

  def all(self):
    return [evening_db for evening_db in self.pages.values() if evening_db]

  def write(self, fn):
    return fn()


class Rehearsal(Room):
  """The room of the demo. Whoever is looking runs it."""

  demo = True

  def __init__(self):
    super().__init__()
    user_db = self.me
    if not bulldogs.runs(user_db):
      flask.abort(404)
    self.hush = not can_read(user_db)  # as on their real page
    self.me = Regular(
      user_db.key,
      user_db.nickname or user_db.name,
      username=user_db.username,
      owns=(bulldogs.CLUB,),
      avatar_url_size=user_db.avatar_url_size,
    )
    self.book = Script(user_db.key, self.now)

  @functools.cached_property
  def members(self):
    first = bulldogs.tonight(self.now)
    away = BIRTHDAYS | {number: days - worlds.DOG_DAYS[1] for number, days in DOG_BIRTHDAYS.items()}
    crew = []
    for number, name, dress in CREW:
      days = away.get(number)
      birthday = None if days is None else (first + timedelta(days=days)).replace(year=1996)
      crew.append(Regular(key_of(number), _(name), dress, birthday=birthday))
    return [self.me, *crew]

  @property
  def pub(self):
    return bulldogs.Pub(_('Η Πατάτα και το Βαρέλι'), '')

  @functools.cached_property
  def drink(self):
    famous = next(db for db in self.members if db.key == key_of(FAMOUS))
    recipe = _('Ρούμι, κόλα, λάιμ, μία τσιπς στο χείλος')
    return bulldogs.drink([famous], 'Cuba ' + famous.nickname, recipe)

  @functools.cached_property
  def menu(self):
    return bulldogs.menu(_('Η Πατάτα και το Πιρούνι'), _(DISHES), bulldogs.tonight(self.now))

  poster = None  # the real one is for the real page

  def url(self, endpoint, **values):
    return flask.url_for(endpoint, demo=True, **values)

  @property
  def home(self):
    return flask.url_for('bulldogs_demo')

  def tell(self, news, *args):
    """Nobody."""


@app.route('/clubs/bulldogs/demo/')
@auth.login_required
def bulldogs_demo():
  return page(Rehearsal())


@app.route('/clubs/bulldogs/demo/again/', methods=['POST'])
@auth.login_required
def bulldogs_demo_again():
  """From the start, as if nobody had tapped anything."""
  room = Rehearsal()
  tapped_or_400()
  flask.session.pop(SAID, None)
  return flask.redirect(room.home)
