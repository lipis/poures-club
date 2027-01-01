"""Who is in the summits, and who runs them (Lipis, 2026-12-30: "let's have one responsible for
the summits ... Nothing goes public ever, only for members of summits. That decided by the owner
of summits and me and the admins").

1. They are one more branch (branches.py): one of us runs them, and so can the admins. The room is
   control/summit_camp.py.
2. Whoever has been to one, or comes to the next, is in all of them. Whoever runs them lets
   others in and puts anybody out with a tap (User.summits). Nobody can ask for it, and the
   admins are always in.
3. Whoever isn't in never hears that there are any: no page, link, picture or line of the tour
   says so, and a new one asks may_read() first.
4. Everybody in there has given their word once, the admins too: the omertà, on one page with the
   rules of the summits (control/summit_camp.py). It doesn't run out.
5. A phone may lie on a table with others around it. So whatever goes to one says neither that it
   is about a summit nor where that is, and what somebody runs is only its title (Branch.secret).

One that is `apart` (control/summit.py) isn't a summit: whoever runs them doesn't hear of it."""

from datetime import date

from google.appengine.ext import deferred
from google.appengine.ext import ndb

import branches
from branches import CHIP
from branches import SPUD
from branches import Step
from branches import Tap
import club_notify
import invites
import model
import push
import summit_shirt_store

KEY = 'summits'
IN, OUT = 'in', 'out'  # User.summits
WORD = 'omerta'  # in User.rules_read, next to the rules of the branches


class Summits(branches.Branch, key=KEY):
  name = 'Summits'
  icon = 'flag-fill'
  # The one who prepares a summit of presidents is called that too.
  title = 'Σέρπα'
  room = 'summit_camp'
  secret = True
  small = 'Αν χαθείς, το συμβόλαιο έχει χάρτη στο πίσω μέρος.'
  why = 'Δεν στήνεται μόνο του.'
  can = (
    'Λες ποιος είναι μέσα. Μπαίνει και βγαίνει κανείς με ένα πάτημα.',
    'Στήνεις το επόμενο: διαλέγεις guest star και έχεις την τελευταία λέξη στο πού και στο πότε.',
    'Βλέπεις ποιος έρχεται, ρωτάς όποιον δεν έχει πει και γράφεις το πλάνο.',
    'Βλέπεις ποιος θέλει μπλουζάκι και σε τι νούμερο, για να τα παραγγείλεις.',
    'Γράφεις κάθε summit, καινούργιο ή παλιό: πότε ήταν, ποιοι ήταν εκεί, ποια φωτογραφία μπαίνει μπροστά.',
    'Στέλνεις μήνυμα στα κινητά όλων όσοι είναι μέσα, και βλέπεις το WhatsApp τους.',
  )
  cannot = (
    'Τίποτα δεν βγαίνει έξω, ούτε από σένα. Δεν υπάρχει κουμπί για αυτό.',
    'Ψηφίζουν μόνο οι ιδρυτές και ο guest star.',
    'Ένα summit με φωτογραφίες το σβήνουν μόνο οι admin.',
  )
  asks = (
    'Η ομερτά αρχίζει από σένα.',
    'Μέσα είναι όποιος ήταν ή έρχεται, όχι όποιος ρωτάει.',
    'Το επόμενο δεν στήνεται μόνο του. Αν αργούν να ψηφίσουν, θύμισέ τους το.',
    'Τα τηλέφωνα είναι για τα summit και για τίποτα άλλο.',
  )
  steps = (
    Step(
      'let-in',
      'Βάλε κάποιον μέσα',
      'Από εκείνη τη στιγμή βλέπει όλα τα summit. Αν ήταν λάθος, βγαίνει το ίδιο εύκολα.',
      tap=Tap(
        'Πρόσθεσε',
        'Μέσα',
        ((SPUD, 'Ήταν στο πρώτο. Το λένε όλοι.'), (CHIP, 'Ρωτάει συνέχεια πού πάμε.')),
      ),
      at='#crew',
    ),
    Step(
      'tell',
      'Γράψε σε όλους όσοι είναι μέσα',
      'Χτυπάει στα κινητά τους, όπου κι αν είναι. Γι’ αυτό δεν λες ποτέ πού πάμε.',
      say='Πέμπτη φεύγουμε. Κανείς δεν ρωτάει πού.',
      at='#send',
    ),
  )


def runs(user_db):
  """Whoever has them, and the admins."""
  return branches.runs(user_db, KEY)


def holder():
  """Whoever runs them, None while the admins do."""
  return branches.runner(KEY)


###############################################################################
# Who is in
###############################################################################
def been_to(user_db):
  """Where they were or are coming, those apart too."""
  return model.Summit.query(model.Summit.user_keys == user_db.key).fetch()


def may_read(user_db, been_dbs=None):
  """been_dbs: been_to(), for whoever has it."""
  if not user_db or not user_db.active:
    return False
  if runs(user_db):
    return True
  if user_db.summits:
    return user_db.summits == IN
  return any(not db.apart for db in (been_to(user_db) if been_dbs is None else been_dbs))


def everybody(summit_dbs):
  """Whoever is in, of the members. summit_dbs: all the summits, without those apart."""
  been = {key for db in summit_dbs for key in db.user_keys}
  return [
    db
    for db in model.User.members()
    if runs(db) or (db.summits == IN if db.summits else db.key in been)
  ]


def move(user_key, old_keys):
  """These accounts were all one person's: where they have been or are coming, their vote for the
  next one and their T-shirts go to the one that stays."""
  now = lambda key: user_key if key in old_keys else key
  for summit_db in model.Summit.query().fetch():
    there = list(dict.fromkeys(map(now, summit_db.user_keys)))
    # Whoever said both comes.
    out = [key for key in dict.fromkeys(map(now, summit_db.out_keys)) if key not in there]
    could = [
      '%s/%s' % (day, now(ndb.Key(model.User, int(user_id))).id())
      for day, user_id in (one.split('/') for one in summit_db.could)
    ]
    could = list(dict.fromkeys(could))
    if (there, out, could) != (summit_db.user_keys, summit_db.out_keys, summit_db.could):
      summit_db.user_keys, summit_db.out_keys, summit_db.could = there, out, could
      summit_db.put()
  for ballot_db in model.SummitBallot.query().fetch():
    ballot_db.star_key = now(ballot_db.star_key)
    ballot_db.declined_key = now(ballot_db.declined_key)
    ballot_db.put()
  # Their id is the voter's. The vote of the one that stays counts, if it has any.
  vote_keys = [ndb.Key(model.SummitVote, key.id()) for key in (user_key, *old_keys)]
  vote_dbs = [db for db in ndb.get_multi(vote_keys) if db]
  if vote_dbs:
    said = vote_dbs[0].to_dict(include=['cities', 'weekends', 'vetoes'])
    model.SummitVote(id=user_key.id(), **said).put()
    ndb.delete_multi(vote_keys[1:])
  summit_shirt_store.join(user_key, old_keys)


###############################################################################
# The word that they give
###############################################################################
def word_on(user_db):
  """The day that they gave it, None until then."""
  day = user_db.rules_read.get(WORD) if user_db else None
  return date.fromisoformat(day) if day else None


def give_word(user_db, day):
  """The caller saves."""
  user_db.rules_read = {**user_db.rules_read, WORD: day.isoformat()}


###############################################################################
# What whoever was let in hears
###############################################################################
def welcome(user_dbs):
  """After invites.QUIET, so that a slip is taken back and nobody knows."""
  wait = (invites.QUIET + invites.SLACK).total_seconds()
  for user_db in user_dbs:
    if not word_on(user_db):
      deferred.defer(say_welcome, user_db.key.id(), _countdown=int(wait))


def say_welcome(user_id):
  """Not if they are out again, or have found the way in by themselves."""
  club_notify.ensure_config()
  user_db = model.User.get_by_id(user_id)
  if may_read(user_db) and not word_on(user_db):
    push.summit_in(user_db)
