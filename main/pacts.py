"""A word for two: a contract between two members, and a word that stops everything between them.

1. They agree on the word away from here. Each of them signs by typing it, on their own, and once
   both have typed the same one it holds. For good: there is no way out of it and no end. Whoever
   forgets it asks the other one. For another word both of them type it again, and until then the
   old one holds.
2. The site doesn't keep the word. What it has are its prints (prints_of()), enough to know it
   when it hears it. Small letters or capitals, with the accents or without, in Greek or in Latin
   ones: it is the same word.
3. It works wherever they are: alone in any box where somebody types, or on the keyboard of a
   computer with no box at all (site/pact.ts). Nobody says it by accident, so nobody is asked
   whether they are sure.
4. From then on nothing that one of them says or sends to the other rings on a phone
   (push.send(), by), the site reminds nobody of what the other one asked for, and they are pale
   for each other wherever there is a photo of them (control/pact.py). The club goes on: matches,
   bets and nights are what they were.
5. The other one hears of it at once, and can say that they have. Only whoever said it says that
   they go on, and then there is nothing left of it: not who it was, nor when, nor how many times.
6. It is between the two of them. Nobody else can see that there is one, an admin neither.

Somebody has one of them, with one other member. The pages are in control/pact.py, and so is who
can begin one."""

import collections
from datetime import date
from datetime import datetime
import hashlib
import re
import secrets
import unicodedata

from google.appengine.api import memcache
from google.appengine.ext import ndb

import greek
import model

LEAST = 4  # letters: a "no" alone in a box isn't a word like that
LONGEST = 40

PAIRS = 'pacts'  # in memcache
KNOWN = 10 * 60  # seconds that these are good for, as every page asks for them

# What sign() says became of it: the other one still has to type it, it holds from now on, the two
# are not the same, or it is the one that they have already.
WAITS, HOLDS, DIFFERS, SAME = 'waits', 'holds', 'differs', 'same'

# A pact as one of the two has it. other: the id of the other one. began: it was their idea, and
# not that of the other one. holds: both have signed. since: the day that they had. typed,
# they_typed: whether there is something of theirs that isn't the word yet. signed, they_signed:
# the days, None without one. said, they_said: when, None when they haven't. heard: whether they
# have heard the other one, and they_heard whether the other one has heard them. word, salt: what
# site/pact.ts knows it by. mark: another one whenever anything has changed.
Side = collections.namedtuple(
  'Side',
  'other began holds since typed they_typed signed they_signed said they_said heard they_heard '
  'word salt mark',
)


###############################################################################
# The word
###############################################################################
# The keys of a Greek word on a keyboard that was left in English. (eggs.ts has them the other
# way around, for an English word on one that was left in Greek.)
KEYS = str.maketrans('ςερτυθιοπασδφγηξκλζχψωβνμ', 'wertyuiopasdfghjklzxcvbnm')


def _plain(text):
  text = unicodedata.normalize('NFD', text.lower())
  return ''.join(letter for letter in text if letter.isalnum())


def letters(text):
  """'Μπλε, Πόρτα!' -> 'μπλεπορτα'. site/pact.ts does the same."""
  return _plain(text).replace('ς', 'σ')


def prints_of(text, salt):
  """What we know a word by: a print of each way that it may come to us, as it is, in Latin
  letters and by its keys. The last one is of its sound, for two people who don't spell it the
  same."""
  ways = {letters(text), re.sub('[^a-z0-9]', '', greek.latin(text)), _plain(text).translate(KEYS)}
  sound = '-'.join(sorted(greek.sounds(text)))
  return {_print(way, salt) for way in ways - {''}} | {_print('~' + sound, salt)}


def _print(way, salt):
  return hashlib.sha256((salt + way).encode()).hexdigest()[:20]


def is_short(word):
  return len(letters(word)) < LEAST


###############################################################################
# What is kept
###############################################################################
def _key(one, other):
  return ndb.Key(model.Pact, '%d-%d' % (min(one, other), max(one, other)))


def _day(text):
  return date.fromisoformat(text) if text else None


def _time(text):
  return datetime.fromisoformat(text) if text else None


def _sides(pact_db):
  """{whose: a Side} of the two."""
  found = {}
  for me, other in (pact_db.who, pact_db.who[::-1]):
    mine, theirs = str(me), str(other)
    days = [_day(day) for day in pact_db.signed.values()]
    found[me] = Side(
      other=other,
      began=me == pact_db.who[0],
      holds=bool(pact_db.word),
      since=max(days) if pact_db.word and days else None,
      typed=mine in pact_db.typed,
      they_typed=theirs in pact_db.typed,
      signed=_day(pact_db.signed.get(mine)),
      they_signed=_day(pact_db.signed.get(theirs)),
      said=_time(pact_db.said.get(mine)),
      they_said=_time(pact_db.said.get(theirs)),
      heard=me in pact_db.heard,
      they_heard=other in pact_db.heard,
      word=tuple(pact_db.word),
      salt=pact_db.salt,
      mark=pact_db.modified.isoformat() if pact_db.modified else '',
    )
  return found


def pairs():
  """{whoever has one: who it is with}, as ids."""
  found = memcache.get(PAIRS)
  if found is None:
    found = {}
    for pact_db in model.Pact.query():
      one, other = pact_db.who
      found.update({one: other, other: one})
    memcache.set(PAIRS, found, time=KNOWN)
  return found


def side_of(user_id):
  """The pact of a member as they have it, or None."""
  other = pairs().get(user_id)
  pact_db = _key(user_id, other).get() if other else None
  return _sides(pact_db)[user_id] if pact_db else None


def is_quiet(one, other):
  """Whether the word is out between these two, by their ids."""
  pact_db = _key(one, other).get() if one and other and pairs().get(one) == other else None
  return bool(pact_db and pact_db.said)


def _change(me, other, step):
  """step(pact_db) changes it and says whether it did, all or nothing. Returns whether it did."""

  @ndb.transactional()
  def change():
    pact_db = _key(me, other).get(use_cache=False)
    if not pact_db or not step(pact_db):
      return False
    pact_db.put()
    return True

  changed = change()
  memcache.delete(PAIRS)
  return changed


def _without(kept, who):
  return {key: value for key, value in kept.items() if key != str(who)}


###############################################################################
# Signing it
###############################################################################
def sign(me, other, word, today):
  """me types the word, for the first time or a new one. Returns (what became of it, whether that
  is news)."""

  @ndb.transactional()
  def change():
    key = _key(me, other)
    pact_db = key.get(use_cache=False)
    if not pact_db:
      pact_db = model.Pact(key=key, who=[me, other], salt=secrets.token_hex(8))
    mine, theirs, before = str(me), str(other), pact_db.typed
    prints = prints_of(word, pact_db.salt)
    if prints & set(pact_db.word) and theirs not in before:
      if mine in before:
        pact_db.typed = _without(before, me)
        pact_db.put()
      return SAME, False
    if not pact_db.word:
      pact_db.signed = {**pact_db.signed, mine: today.isoformat()}
    if prints & set(before.get(theirs, ())):
      pact_db.word, pact_db.typed = sorted(prints | set(before[theirs])), {}
      pact_db.put()
      return HOLDS, True
    pact_db.typed = {**before, mine: sorted(prints)}
    pact_db.put()
    return DIFFERS if theirs in before else WAITS, mine not in before

  done = change()
  memcache.delete(PAIRS)
  return done


def take_back(me, other):
  """What only they have typed so far. Without a word yet nothing is left of it, unless the other
  one has typed something."""

  @ndb.transactional()
  def change():
    pact_db = _key(me, other).get(use_cache=False)
    if not pact_db or str(me) not in pact_db.typed:
      return
    pact_db.typed = _without(pact_db.typed, me)
    if not pact_db.word:
      pact_db.signed = _without(pact_db.signed, me)
    if pact_db.word or pact_db.typed:
      pact_db.put()
    else:
      pact_db.key.delete()

  change()
  memcache.delete(PAIRS)


###############################################################################
# Saying it
###############################################################################
def is_word(side, text):
  return bool(side.holds and set(side.word) & prints_of(text, side.salt))


def say(me, side, now):
  """Everything stops between them. False when it had already, as with a second tap."""

  def step(pact_db):
    if str(me) in pact_db.said:
      return False
    pact_db.said = {**pact_db.said, str(me): now.isoformat(timespec='microseconds')}
    return True

  return _change(me, side.other, step)


def hear(me, side):
  """They have heard the other one."""

  def step(pact_db):
    if str(side.other) not in pact_db.said or me in pact_db.heard:
      return False
    pact_db.heard = [*pact_db.heard, me]
    return True

  return _change(me, side.other, step)


def go_on(me, side):
  """Whoever said it says that they go on. They do, unless the other one has said it too."""

  def step(pact_db):
    if str(me) not in pact_db.said:
      return False
    pact_db.said = _without(pact_db.said, me)
    # When both had said it they have heard the other one too.
    pact_db.heard = [me] if str(side.other) in pact_db.said else []
    return True

  return _change(me, side.other, step)


###############################################################################
# When an account goes
###############################################################################
def forget(user_keys, kept=None):
  """Somebody is deleted, or two members are one from now on: kept is that one's key."""
  gone = {key.id() for key in user_keys}
  now_is = lambda one: kept.id() if one in gone else one
  for pact_db in model.Pact.query().fetch():
    if not gone & set(pact_db.who):
      continue
    who = [now_is(one) for one in pact_db.who] if kept else []
    if len(set(who)) == 2 and not _key(*who).get():
      moved = lambda kept_of: {str(now_is(int(one))): value for one, value in kept_of.items()}
      model.Pact(
        key=_key(*who),
        who=who,
        word=pact_db.word,
        salt=pact_db.salt,
        typed=moved(pact_db.typed),
        signed=moved(pact_db.signed),
        said=moved(pact_db.said),
        heard=[now_is(one) for one in pact_db.heard],
      ).put()
    pact_db.key.delete()
  memcache.delete(PAIRS)
