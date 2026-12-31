"""Where the places of the poker club (poker_house.py) really are: the street and the bell to
ring. Each is somebody's home, so it is only for whoever comes (Lipis, 2026-12-31: "use them
with caution and only reveal them to the final participants"):

- Its own member writes it, reads it and takes it away, on the form of their place. Whoever
  runs the club can write the one of anybody who hasn't, and from then on knows only that it
  is there. They can take it away, and never write over what somebody else wrote.
- On a night there it is for its host and for whoever is asked and says yes. It is hidden
  again as soon as they change their mind, and for everybody once the night is over. Whoever
  can still say yes finds it in a sealed envelope, and the rest don't hear that there is one.
- Anybody can make a night and put it at somebody else's place, so nothing of this happens
  before whoever lives there is in it themselves.
- A night of the whole club has a link that anybody can pass on. Whoever sits down with that
  has to be one of us (User.in_crew): a guest with no account asks whoever called them.
- A guest of the lobby (lounge.py) needs the link that is only theirs, and to say yes with it.
  The one for everybody goes around too.
- To be an admin, a captain or a founder opens nothing. They see it when they come.
- A rehearsal shows it to nobody but its host. A demo, which opens for anybody, has the
  address of nobody.

It has a model of its own, so that whatever draws, lists or sends a place has nothing of it to
give away: House doesn't have it. The pages get it from on_night() and from written(), and for
a guest of the lobby control/lounge.py asks for_guest()."""

from collections import namedtuple
import re
import urllib.parse

from google.appengine.ext import ndb

import model
import poker_house
import poker_store

MAX = 400  # letters: a link out of the address bar of Google Maps is a long one
BELL_MAX = 60
# What the phone gives to whoever shares a place out of Google Maps: only a link, or some
# words with one. No other link gets on the button.
LINK = re.compile(
  r'https://(?:maps\.app\.goo\.gl|goo\.gl/maps|(?:www|maps)\.google\.[a-z.]{2,6}/maps)[/?]\S+'
)
MAPS = 'https://www.google.com/maps/'

# street and bell as they are read, and url: the way there with Google Maps. A link that was
# written alone has no street, and sealed there is nothing in it.
Address = namedtuple('Address', 'street bell url')
SEALED = Address('', '', '')
# The station under New York that isn't on any map, for the demo.
NOWHERE = 'Grand Central Terminal, 89 E 42nd St, New York', 'Track 61'


###############################################################################
# What is written
###############################################################################
def _key(user_id):
  return ndb.Key(model.PokerAddress, int(user_id))


def is_there(user_db):
  return _key(user_db.key.id()).get() is not None


def written(user_db):
  """What is saved for a member's place, for the one who lives there: (street, bell, the User
  who typed it if that was somebody else), all of them empty without one."""
  address_db = _key(user_db.key.id()).get()
  if not address_db:
    return '', '', None
  by_db = address_db.by_key.get() if address_db.by_key not in (None, user_db.key) else None
  return address_db.street, address_db.bell, by_db


def _tidy(text, most):
  return ' '.join((text or '').split())[:most].strip()


def save(user_db, street, bell, by_db):
  """An empty street takes it away. Returns whether it was theirs to change."""
  key = _key(user_db.key.id())
  street, bell = _tidy(street, MAX), _tidy(bell, BELL_MAX)

  @ndb.transactional()
  def write():
    address_db = key.get(use_cache=False)
    if address_db and by_db.key not in (user_db.key, address_db.by_key):
      return False
    if (address_db and (address_db.street, address_db.bell)) == (street, bell):
      return True
    if street:
      model.PokerAddress(key=key, street=street, bell=bell, by_key=by_db.key).put()
    elif address_db:
      key.delete()
    return True

  done = write()
  if done:
    poker_house.show(user_db)
  return done


def delete(user_db):
  _key(user_db.key.id()).delete()
  poker_house.show(user_db)


def forget(user_ids, kept=None):
  """These members are on their way out: see poker_house.forget()."""
  for user_id in user_ids:
    address_db = _key(user_id).get()
    if address_db and kept and not _key(kept).get():
      by_key = address_db.by_key if address_db.by_key != ndb.Key(model.User, user_id) else None
      model.PokerAddress(
        key=_key(kept),
        street=address_db.street,
        bell=address_db.bell,
        by_key=by_key or ndb.Key(model.User, kept),
      ).put()
    _key(user_id).delete()


###############################################################################
# Who reads it
###############################################################################
def _apart(street):
  """(its words, the link to Google Maps that was written with them or '')."""
  link = LINK.search(street)
  if not link:
    return street, ''
  return ' '.join(street.replace(link[0], ' ').split()).strip(' ,'), link[0]


def way_to(street):
  """(its words, the link to Google Maps for the way there from wherever they are)."""
  words, link = _apart(street)
  asked = {'api': 1, 'destination': street}
  return words, link or '%sdir/?%s' % (MAPS, urllib.parse.urlencode(asked))


def on_map(street):
  """What Google Maps makes of it, for whoever wrote it to see that it is the right door."""
  asked = {'api': 1, 'query': street}
  link = _apart(street)[1] if street else ''
  return link or (street and '%ssearch/?%s' % (MAPS, urllib.parse.urlencode(asked)))


def _home(night_db):
  """Whose place it is at, once they are in it too: they have it, or they said yes."""
  house = poker_house.at(night_db)
  if not house:
    return None
  comes = poker_store.is_own(house.user, night_db) or poker_store.at_table(house.user, night_db)
  return house.user if comes else None


def _at(night_db):
  """The address of a night, whoever asks. None without one, and once it is over: also when
  it is opened again to fix a mistake."""
  if night_db.status == 'closed' or night_db.seconds is not None:
    return None
  if night_db.demo:
    street, bell = NOWHERE
  else:
    home_db = _home(night_db)
    street, bell, _by = written(home_db) if home_db else ('', '', None)
  if not street:
    return None
  words, url = way_to(street)
  return Address(words, bell, url)


def sees(user_db, night_db):
  """Whether a night that isn't over yet opens the envelope for this visitor."""
  if not user_db or not user_db.key or not user_db.active:
    return False
  if poker_store.is_own(user_db, night_db) or poker_house.lives_there(user_db, night_db):
    return True
  if night_db.rehearsal or not poker_store.at_table(user_db, night_db):
    return False
  return bool(night_db.private or user_db.in_crew)


def on_night(user_db, night_db, asked=False):
  """The Address for the page of a night, SEALED for whoever can still say yes, or None.
  asked: as whoever hasn't answered sees it, for the host who has a look at the invitation."""
  opens = not asked and sees(user_db, night_db)
  if not opens and not asked:
    waits = poker_store.can_sit(user_db, night_db) and not poker_store.at_table(user_db, night_db)
    if not waits or not (night_db.private or user_db.in_crew):
      return None
  address = _at(night_db)
  return address if opens or not address else SEALED


def is_missing(night_db):
  """A night is coming to a member's place and nobody has written where that is."""
  if night_db.demo or night_db.status != 'open':
    return False
  house = poker_house.at(night_db)
  return bool(house) and not is_there(house.user)


def for_guest(night_db, said_yes):
  """The same for a guest of the lobby, who comes only for the company: control/lounge.py asks,
  for whoever has a link of their own from the one who runs the night."""
  address = None if night_db.rehearsal else _at(night_db)
  return address if said_yes or not address else SEALED
