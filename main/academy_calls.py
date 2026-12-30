"""A call to run or to ride with us, on WhatsApp (Lipis, 2026-12-30: "something quick" to invite
people "with a message on WhatsApp", which gets it ready).

1. Whoever has the runners and the riders of the Academy says who, by name or out of their
   Google Contacts, and what for (academy.CLUBS). The message is written for them, with a way in
   for that person alone, and they send it by hand: nothing leaves from the site.
2. The way in is a page with who calls them and what for. With a yes, and their Google account,
   they are in. Whoever calls them is the one who says who gets in (invites.py), so nobody else
   is asked. Somebody who is a member already does the same.
3. It is good for one person. Whoever says yes first has it, and it opens nothing after that, nor
   KEPT after it was sent, nor once it was taken back or whoever sent it lost the Academy.
4. The name and the phone are here only until then, and only whoever wrote them sees them.
5. A no needs no reason, and until the end it can become a yes.

The card and the page are in control/academy_calls.py. A yes of somebody who isn't signed in waits
for Google in auth.py."""

from datetime import timedelta
import secrets

from google.appengine.ext import ndb

import academy
import greek
import i18n
import invites
import model

KEPT = timedelta(days=30)
LONGEST = 40  # letters of a name
MOST = 50  # at once

OPEN, NO, IN, OFF = 'open', 'no', 'in', 'off'
WAITS = (OPEN, NO)

# What the message says, for each thing that it can be about. They take turns, so that two
# friends don't get the same one.
LINES = {
  ('marathon',): (
    '{name}, άσε το κινητό και πάμε για τρέξιμο. Κανείς δεν μένει πίσω: περιμένουμε και όποιον δένει τα κορδόνια του.',
    '{name}, ο καναπές σου παραπονέθηκε ότι κουράστηκε. Έλα για τρέξιμο με την παρέα, να ξεκουραστεί κι αυτός.',
    '{name}, μας λείπει ένα ζευγάρι παπούτσια στο τρέξιμο, και σκέφτηκα τα δικά σου. Πάμε χαλαρά: όποιος λαχανιάζει ακούει, και οι άλλοι μιλάνε.',
  ),
  ('cycling',): (
    '{name}, φούσκωσε τα λάστιχα και πάμε βόλτα με τα ποδήλατα. Στην ανηφόρα περιμένουμε, στην κατηφόρα φωνάζουμε.',
    '{name}, το ποδήλατό σου ρωτάει πού χάθηκες. Έλα με την παρέα, και τον αέρα τον κόβουμε εμείς.',
    '{name}, άσε το κινητό και πιάσε τιμόνι. Βγαίνουμε με τα ποδήλατα, και η στάση για καφέ είναι μέρος της προπόνησης.',
  ),
  academy.CLUBS: (
    '{name}, άσε το κινητό και πάμε έξω. Τρέξιμο ή ποδήλατο, διάλεξε εσύ. Ο καναπές δεν είναι στις επιλογές.',
    '{name}, με τα πόδια ή με το ποδήλατο, βγαίνουμε και σε θέλουμε μαζί. Το κινητό μένει στην τσέπη.',
  ),
}
WAY_IN = 'Μπες από εδώ. Ανοίγει μόνο για σένα:'


def address(secret):
  """The page behind the link."""
  return '/academy/join/%s/' % secret


def called(name):
  """How a text in the language of the moment calls them, by their first name."""
  name, lang = (name or '').split(' ')[0], i18n.get_lang()
  return greek.vocative(name) if lang == i18n.DEFAULT else greek.shown(name, lang)


def words(call_db):
  """What the message says, up to the way in."""
  lines = LINES[tuple(call_db.clubs)]
  return i18n.gettext(lines[call_db.line % len(lines)], name=called(call_db.name))


###############################################################################
# Reading them
###############################################################################
def is_good(call_db, now):
  """Whether it still opens for somebody."""
  if call_db.state not in WAITS or now >= call_db.at + KEPT:
    return False
  by_db = call_db.by_key.get()
  return all(academy.keeps(by_db, club) for club in call_db.clubs)


def by_secret(secret, now):
  """The one with that link, or None if it opens nothing (any more)."""
  call_db = model.AcademyCall.get_by_id(secret)
  return call_db if call_db and is_good(call_db, now) else None


def is_in(call_db, user_db):
  """Whether there is nothing left in it for them."""
  return all(invites.is_member(user_db, club) for club in call_db.clubs)


def of(user_db, now):
  """Those that they sent and nobody has said yes to, the last one first."""
  sent = model.AcademyCall.query(model.AcademyCall.by_key == user_db.key)
  return sorted((db for db in sent if is_good(db, now)), key=lambda db: db.at, reverse=True)


###############################################################################
# What happens to one
###############################################################################
def call(by_db, name, phone, clubs, now):
  """A new one, or None when there is nothing to send: nobody by that name, nowhere to go, or
  far too many out there already."""
  name = ' '.join((name or '').split())[:LONGEST].strip()
  clubs = [club for club in academy.CLUBS if club in clubs]
  sent = of(by_db, now)
  if not name or not clubs or len(sent) >= MOST:
    return None
  call_db = model.AcademyCall(
    id=secrets.token_urlsafe(9),
    by_key=by_db.key,
    at=now,
    state=OPEN,
    clubs=clubs,
    name=name,
    phone=phone or '',
    line=sum(one.clubs == clubs for one in sent),
  )
  call_db.put()
  return call_db


@ndb.transactional()
def _move(call_db, states, state, **values):
  """Returns whether it was in one of these states, and is in the other by now."""
  call_db = call_db.key.get(use_cache=False)
  if not call_db or call_db.state not in states:
    return False
  call_db.populate(state=state, **values)
  call_db.put()
  return True


def take_back(call_db):
  return _move(call_db, WAITS, OFF)


def bring_back(call_db):
  """The Undo of that."""
  return _move(call_db, (OFF,), OPEN)


def say_no(call_db):
  return _move(call_db, (OPEN,), NO)


def say_yes(call_db, user_db, now):
  """They get in, with everything that comes with it (invites.py). Returns whether it was
  theirs to say: somebody else may have been faster, and whoever is in already has no use
  for it."""
  if user_db.key == call_db.by_key or user_db.outsider or is_in(call_db, user_db):
    return False
  if not _move(call_db, WAITS, IN, who_key=user_db.key, name='', phone=''):
    return False
  invites.welcome(call_db.clubs, call_db.by_key.get(), user_db, now)
  return True


###############################################################################
# When it is over
###############################################################################
def forget_old(now):
  """Every morning: the ones whose time is over, and those that were taken back. Returns how
  many."""
  over = {
    *model.AcademyCall.query(model.AcademyCall.at < now - KEPT).fetch(keys_only=True),
    *model.AcademyCall.query(model.AcademyCall.state == OFF).fetch(keys_only=True),
  }
  ndb.delete_multi(over)
  return len(over)


def forget(user_keys, kept=None):
  """These members are gone, or are one with somebody else from now on: kept is that one's
  key."""
  for user_key in user_keys:
    for name in ('by_key', 'who_key'):
      call_dbs = model.AcademyCall.query(getattr(model.AcademyCall, name) == user_key).fetch()
      if kept:
        for call_db in call_dbs:
          setattr(call_db, name, kept)
        ndb.put_multi(call_dbs)
      else:
        ndb.delete_multi([call_db.key for call_db in call_dbs])
