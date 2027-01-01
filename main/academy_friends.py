"""The clubs out there that the Academy is good friends with, and who links us with each of them
(2027-01-01: "so they know who we are good friends with").

1. Whoever has the runners and the riders of the Academy writes them on its page, right there where
   everybody reads them: what a club is called, a line about it and its site. One is there from the
   start, Metrisis, which has a page of its own (metrisis.py). It changes and goes like any other,
   and nothing about the rest of them is in the code.
2. The people that we share with it are its external consultants: one of us who is in both, or
   somebody of theirs, by the name that we call them, with what they do there. It is a title and
   nothing else. It opens no door here, and whoever has it needs no account.
3. The clubs are for everybody, and also for whoever holds an invitation to one of SPORTS. The
   people are only for the crew. Everybody else hears how many they are: somebody from outside
   has signed nothing with us.
4. One of us who is there can take themselves off.
5. With a partnership agreement a friend is a partner club (2027-01-01: "a special contract
   for collaborating with the different external clubs"). Whoever runs the Academy signs first, and
   sends the link by hand. Whoever opens it signs for their club with their name, and needs no
   account. Without an answer it opens nothing after KEPT. Either of the two ends it whenever they
   like, and then the paper is gone.
6. That a club is a partner, and since when, is for everybody. The paper and the two names on it are
   for whoever runs the Academy and for whoever has the link. It keeps the terms that were signed.

They all are in one model.AcademyFriends, so that of two taps at once the second finds what the
first one did. The page is in control/academy_friends.py."""

from datetime import date
from datetime import timedelta
import secrets
from urllib.parse import urlsplit
import uuid

from google.appengine.ext import ndb

import clubs
import metrisis
import model

ID = 'academy'  # as of the blackboard: there is one that is open
NAME, LINE, LINK = 60, 140, 200  # letters
MOST = 24  # clubs, and people in each
KEPT = timedelta(days=30)  # without an answer
# What the two clubs agree on. A paper that is signed keeps the ones that it had.
TERMS = (
  'Τα δύο club είναι φίλοι και συνεργάτες. Κανένα δεν πληρώνει και κανένα δεν χρωστάει.',
  'Όποιος έρχεται από το ένα στο άλλο είναι καλεσμένος: παίζει, τρέχει και πίνει καφέ μαζί μας.',
  'Όποιος είναι και στα δύο λέγεται εξωτερικός συνεργάτης, αν το θέλει κι εκείνος.',
  'Κάθε club κρατάει τα μέλη του, τους κανόνες του και τη βαθμολογία του.',
  'Ότι συνεργαζόμαστε το λέμε σε όλους. Ονόματα και τηλέφωνα μένουν μεταξύ μας.',
  'Το σταματάει όποιος θέλει, όποτε θέλει, χωρίς εξηγήσεις.',
)
# What the Academy has under its roof. An invitation to one of these says who our friends are.
SPORTS = (clubs.TENNIS, clubs.MARATHON, clubs.CYCLING, clubs.SNOW)


def read():
  """[{id, name, line, url, people: [{id, user, name, does}], paper}], the oldest friends first.
  user: the id of one of us, None for somebody from outside, who has a name. paper: None, or the
  agreement: {secret, club, terms, by, name, day, theirs: None or {name, day}, no}. by, name: who
  signed for the Academy."""
  return _with_first(model.AcademyFriends.get_by_id(ID))


def by_id(club_id):
  return _by_id(read(), club_id)


def _with_first(friends_db):
  """Its clubs, with Metrisis in front until the first change saves it with them. One that somebody
  has already written by that name is the same."""
  found = friends_db.clubs if friends_db else []
  if friends_db and friends_db.has_first:
    return found
  first = metrisis.friend()
  same = next((one for one in found if one['name'].casefold() == first['name'].casefold()), None)
  if same:
    return [{**one, 'id': first['id']} if one is same else one for one in found]
  return [first, *found]


@ndb.transactional()
def _change(step):
  """step() changes the list as it is at this moment. Returns what step() does, and with a False
  nothing is saved."""
  friends_db = model.AcademyFriends.get_by_id(ID, use_cache=False) or model.AcademyFriends(id=ID)
  found = [{**club, 'people': list(club['people'])} for club in _with_first(friends_db)]
  done = step(found)
  if done:
    friends_db.clubs, friends_db.has_first = found, True
    friends_db.put()
  return done


def clean(text, longest):
  """On one line."""
  return ' '.join((text or '').split())[:longest].strip()


def clean_url(text):
  """The address of a site, '' without one and None for what isn't one."""
  text = (text or '').strip()
  if not text:
    return ''
  url = text if '://' in text else 'https://' + text
  try:
    parts = urlsplit(url)
    is_good = parts.scheme in ('http', 'https') and '.' in (parts.hostname or '')
  except ValueError:
    return None
  return url if is_good and len(url) <= LINK and not any(map(str.isspace, url)) else None


def _by_id(rows, row_id):
  return next((row for row in rows if row['id'] == row_id), None)


def _new_id():
  return uuid.uuid4().hex[:10]


###############################################################################
# The clubs
###############################################################################
def save(name, line, url, club_id=None):
  """A new friend, or another name, line or site of one. Returns whether it is there: nobody is
  a friend twice."""
  name, line, url = clean(name, NAME), clean(line, LINE), clean_url(url)
  if not name or url is None:
    return False

  def step(found):
    same = next((one for one in found if one['name'].casefold() == name.casefold()), None)
    if club_id:
      club = _by_id(found, club_id)
      if not club or (same and same is not club):
        return False
    elif same:
      club = same  # the same tap, once more
    elif len(found) >= MOST:
      return False
    else:
      club = {'id': _new_id(), 'people': [], 'paper': None}
      found.append(club)
    club.update(name=name, line=line, url=url)
    return True

  return _change(step)


def drop(club_id):
  """With whoever links us."""

  def step(found):
    club = _by_id(found, club_id)
    if club:
      found.remove(club)
    return bool(club)

  return _change(step)


###############################################################################
# The agreement
###############################################################################
def is_partner(club):
  return bool(club['paper'] and club['paper']['theirs'])


def day_of(signature):
  return date.fromisoformat(signature['day'])


def opens(club, today):
  """Whether the link of its paper opens, or still waits for an answer."""
  return bool(club['paper']) and (is_partner(club) or today < day_of(club['paper']) + KEPT)


def by_secret(secret, today):
  """The club with that paper, None for a link that opens nothing (any more)."""
  return next(
    (one for one in read() if opens(one, today) and one['paper']['secret'] == secret), None
  )


def offer(club_id, by_db, today):
  """Whoever runs the Academy signs a paper for it. One that waits already is the same, and one
  without an answer makes room for another."""

  def step(found):
    club = _by_id(found, club_id)
    if not club or opens(club, today):
      return False
    club['paper'] = {
      'secret': secrets.token_urlsafe(12),
      'club': club['name'],
      'terms': list(TERMS),
      'by': by_db.key.id(),
      'name': by_db.nickname or by_db.name,
      'day': today.isoformat(),
      'theirs': None,
      'no': False,
    }
    return True

  return _change(step)


def _answer(secret, today, step):
  """step() changes a paper that waits for its second signature."""

  def with_paper(found):
    for club in found:
      if opens(club, today) and club['paper']['secret'] == secret and not is_partner(club):
        club['paper'] = step(club['paper'])
        return True
    return False

  return _change(with_paper)


def sign(secret, name, today):
  """Returns whether it was theirs to sign: there is a name, and nobody has been faster."""
  name = clean(name, NAME)
  theirs = {'name': name, 'day': today.isoformat()}
  return bool(name) and _answer(
    secret, today, lambda paper: {**paper, 'theirs': theirs, 'no': False}
  )


def say_no(secret, today):
  """Until the end it can become a yes."""
  return _answer(secret, today, lambda paper: {**paper, 'no': True})


def end(secret):
  """By one of the two."""

  def step(found):
    club = next((one for one in found if one['paper'] and one['paper']['secret'] == secret), None)
    if club:
      club['paper'] = None
    return bool(club)

  return _change(step)


###############################################################################
# Whoever links us
###############################################################################
def _is_same(one, other):
  if one['user'] or other['user']:
    return one['user'] == other['user']
  return one['name'].casefold() == other['name'].casefold()


def add_person(club_id, name, does, user_db=None):
  """user_db: one of us, and then there is no name to keep. Somebody who is there already does
  something else from now on. Returns whether they are there."""
  person = {
    'id': _new_id(),
    'user': user_db.key.id() if user_db else None,
    'name': '' if user_db else clean(name, NAME),
    'does': clean(does, NAME),
  }
  if not (person['user'] or person['name']):
    return False

  def step(found):
    club = _by_id(found, club_id)
    if not club:
      return False
    same = next((one for one in club['people'] if _is_same(one, person)), None)
    if same:
      club['people'][club['people'].index(same)] = {**person, 'id': same['id']}
    elif len(club['people']) >= MOST:
      return False
    else:
      club['people'].append(person)
    return True

  return _change(step)


def person_of(club_id, person_id):
  club = by_id(club_id)
  return _by_id(club['people'], person_id) if club else None


def drop_person(club_id, person_id):
  def step(found):
    club = _by_id(found, club_id)
    person = _by_id(club['people'], person_id) if club else None
    if person:
      club['people'].remove(person)
    return bool(person)

  return _change(step)


def forget(user_keys, kept=None):
  """These members are gone, or are one with somebody else from now on: kept is that one's key."""
  gone = {key.id() for key in user_keys}

  def step(found):
    is_new = False
    for club in found:
      people = []
      for person in club['people']:
        if person['user'] in gone:
          is_new = True
          person = {**person, 'user': kept.id()} if kept else None
        if person and not any(_is_same(one, person) for one in people):
          people.append(person)
      club['people'] = people
      paper = club['paper']
      if paper and paper['by'] in gone:
        # The Academy has still signed, without the name of whoever did it.
        is_new = True
        by = {'by': kept.id()} if kept else {'by': None, 'name': ''}
        club['paper'] = {**paper, **by}
    return is_new

  # Most of the time there is nothing of theirs.
  has_paper = any(club['paper'] and club['paper']['by'] in gone for club in read())
  if has_paper or any(person['user'] in gone for club in read() for person in club['people']):
    _change(step)
