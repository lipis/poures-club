"""Who runs what (Lipis, 2026-12-30: "who runs what ... full control and like concrete rules
what they can do ... and have that in their pages as well").

1. A branch is a part of Poures Club that somebody runs without being an admin: a club and its
   captain, Stoixismash, the runners of the Academy. On the site it is a department. One person
   has it. An admin can do whatever its rules let them do, so while nobody has it the admins run
   it. (The Academy calls the places where it is its branches too: academy.py.) Two more are on
   top of all of them, the CEO and the admins: nobody gives those here, and they have a contract
   like everybody else.
2. Every branch has rules: what they can do, what isn't theirs and what we ask of them. They say
   what the code does, so the two of them change together, and nobody has a switch for it.
3. The admins give a branch to somebody, move it and take it back (control/branch.py). Whoever
   gets one hears it ten minutes later: what was a slip was never said.
4. The rules are what stands on the contract of whoever has it (hiring.py), one tap away from
   the room that they run it from for as long as it is theirs. Whoever may do the same without
   having it, like an admin, has the rules in there. The way in is a door on its own page, for
   them and for the admins.
5. In there they also have a line to LISTENS ("Just a simple thing to talk to me"): what is
   missing, what happened. It rings on the phone and gets a line back. It is between the two of
   them, so the other admins don't hear of it (branch_talk.py).
6. Each has a training: a few steps on one page, and at the end the contract to sign. A new one
   is locked until then, and nobody else sees whose it is going to be (training.py).

A new branch is a class with its rules, here or next to its pages, and nothing else. Its key in
User.branches says whose it is, runs() who may, {{branch.card(key)}} is what goes in its room and
{{branch.door(key)}} on its page. Whatever else asks whether it is somebody's to run goes by
runs(), or by User.in_training(), and whatever says to the others whose it is by runner()."""

import collections
from datetime import date
import importlib
import zlib

import flask

import academy
import academy_store
import captains
import clubs
import model
import my_runs
import poker_store

LISTENS = my_runs.OWNER

BRANCHES = {}  # by key, in the order of the control room

# A step of a training (training.py). key: saved, so it never changes. title: what to do. text:
# a line about it. tap, say: what it is tried on, right there on the page. chat: whether what
# they say goes from their own WhatsApp, and not as a notification of ours. at: its place in the
# room, like '#members'. seen: for what the site finds out by itself, whether they have done it.
# own: the template with the taps of one that is done for real, right there, where nobody says "I
# did it".
Step = collections.namedtuple(
  'Step', 'key title text tap say chat at seen own', defaults=('', None, '', False, '', None, '')
)

# Somebody made up, or two of them, as [(name, a line about them)], with a button `do` on each.
# Whoever was tapped is `done`.
Tap = collections.namedtuple('Tap', 'do done rows')

SPUD, CHIP = 'Πατάτας', 'Τσιπς'


class Branch:
  """class Shop(Branch, key='shop'). The key is saved and it is an address, so it never changes.
  The texts are in Greek, and i18n.py has the rest."""

  name = ''
  icon = ''  # of Bootstrap Icons, or the address of a picture
  title = 'Ιδιοκτήτης'  # what whoever has it is called
  room = ''  # the endpoint of what they run it from
  can = ()
  cannot = ()
  asks = ()
  small = 'Διάβασες ως εδώ κάτω; Τότε έχεις ήδη τα προσόντα.'  # the small print of its contract
  steps = ()  # of its training, besides the ones of every branch
  fields = ('branches',)  # of the User, where it says whose it is
  why = ''  # what it is for, in a line
  # For the admins, in English like the rest of their pages: how it is without anybody, what
  # comes first when nobody can have it yet, and what they type to give it.
  nobody = 'Nobody. The admins run it.'
  first = 'There is nobody to give it to yet.'
  detail = ''
  # It goes with something else that they have, so nobody gives it or takes it back from here.
  # first says what that is.
  fixed = False
  # Nothing about it is said outside its own room, not even on their own pages.
  quiet = False
  # Everybody may hear that there is such a job (hiring.py): it says so on the picture that a chat
  # shows of its contract, and it can be an open position. For the rest that picture says nothing.
  known = False
  # Others may be looking at a phone, or at the top of a page. There its name isn't said, only
  # its title.
  secret = False
  # Where it is on the tree (branch_tree.py): the key of the branch that it is a part of, whether
  # it stands next to the tree, and whether it is on top of it. What is on top has nothing to
  # learn, only a contract to sign.
  under = ''
  apart = False
  top = False

  def __init_subclass__(cls, key=None):
    super().__init_subclass__()
    if key:
      BRANCHES[key] = cls(key)

  def __init__(self, key):
    self.key = key

  def url(self):
    """Where they run it from, '' while there is no such page."""
    return flask.url_for(self.room)

  def is_room(self, endpoint, args):
    """Whether it is run from this page of the site. args: what its address says."""
    return endpoint == self.room

  def place(self, step):
    """The address of a step in the room."""
    return self.url() + step.at

  #############################################################################
  # Whose it is
  #############################################################################
  def has(self, user_db):
    return self.key in user_db.branches

  def query(self):
    """Whoever may have it."""
    return model.User.query(model.User.branches == self.key)

  def holders(self, user_dbs=None):
    """Whoever has it: one, or nobody. Only the admins are more. user_dbs: everybody, for
    whoever has them."""
    user_dbs = self.query() if user_dbs is None else user_dbs
    return [db for db in user_dbs if db.active and self.has(db)]

  def holder(self, user_dbs=None):
    """Whoever has it, None while nobody does."""
    return next(iter(self.holders(user_dbs)), None)

  def has_key(self, user_db):
    """Whoever has it, and the admins: they find the door of its room on its page."""
    if not user_db or not user_db.active:
      return False
    return self.has(user_db) or bool(user_db.admin and self.shows_to(user_db))

  def is_run_by(self, user_db):
    """Whoever may do what its rules say."""
    return self.has_key(user_db) and not user_db.in_training(self.key)

  def is_locked(self, user_db):
    """Whether it is theirs, and its room opens at the end of the training. Not for whoever
    may be in there anyway, like a founder in the room of a club."""
    return self.has(user_db) and user_db.in_training(self.key) and not self.is_run_by(user_db)

  def shows_to(self, admin_db):
    """Whether an admin has anything to do with it. For the rest there is no such branch."""
    return True

  def is_heard_by(self, user_db):
    """Whether somebody of the crew finds it on the page with the structure
    (control/organization.py)."""
    return self.known

  def may_have(self, user_db):
    return user_db.active and not user_db.outsider

  def heirs(self, user_dbs):
    """Whoever an admin can give it to."""
    return [user_db for user_db in user_dbs if self.may_have(user_db)]

  def put(self, user_db, on):
    """Theirs from now on, or not any more."""
    rest = [key for key in user_db.branches if key != self.key]
    user_db.branches = [*rest, self.key] if on else rest

  def move(self, user_dbs, to_db, detail=''):
    """To one of user_dbs, who are everybody, and with None back to the admins. The caller
    saves whoever changed."""
    for user_db in user_dbs:
      if user_db is to_db or self.has(user_db):
        self.put(user_db, user_db is to_db)

  def detail_of(self, user_dbs):
    """What was typed for it."""
    return ''

  def moved(self):
    """It is saved: whatever has to know."""

  #############################################################################
  # What there is to do (branch_desk.py)
  #############################################################################
  @property
  def can_wait(self):
    """Whether anything ever does. Every page asks, so the rest aren't asked any more."""
    return type(self).waits is not Branch.waits

  def waits(self, user_db):
    """The branch_desk.Things that wait for user_db, who has it."""
    return []

  def waits_at(self):
    """Where they are, in its room."""
    return self.url()

  def told_of(self, things):
    """(title, body) of the one notification for all of them, in the language of the moment."""
    raise NotImplementedError

  #############################################################################
  # The rules
  #############################################################################
  @property
  def lists(self):
    """How they stand on the contract: (what they are, icon, title, the rules) of each list."""
    return [
      ('can', 'check-lg', 'Στα χέρια σου', self.can),
      ('cannot', 'x-lg', 'Όχι στα χέρια σου', self.cannot),
      ('asks', 'heart-fill', 'Τι σου ζητάμε', self.asks),
    ]

  @property
  def lines(self):
    return [line for *_list, lines in self.lists for line in lines]

  @property
  def edition(self):
    """Another number for every other set of rules."""
    return number('\n'.join(self.lines))

  def read_on(self, user_db):
    """The day that they signed these. None before that, and once a rule changes."""
    edition, day, *_lines = user_db.rules_read.get(self.key) or (None, None)
    return date.fromisoformat(day) if edition == self.edition else None

  def new_lines(self, user_db):
    """The ones that weren't there when they signed."""
    _edition, _day, *lines = user_db.rules_read.get(self.key) or (None, None)
    return [line for line in self.lines if number(line) not in lines[0]] if lines else []

  def read(self, user_db, day):
    """The caller saves."""
    signed = [self.edition, day.isoformat(), [number(line) for line in self.lines]]
    user_db.rules_read = {**user_db.rules_read, self.key: signed}


def number(text):
  """Of a rule, or of many, to tell later whether it is still the same."""
  return zlib.crc32(text.encode())


def runs(user_db, key):
  """Whether somebody may do what the rules of a branch say."""
  return BRANCHES[key].is_run_by(user_db)


def holder(key):
  """Whoever has it, or None."""
  return BRANCHES[key].holder()


def runner(key):
  """Whoever has it and runs it already, for what they have to hear. None while it is with
  whoever runs it when it is nobody's."""
  user_db = holder(key)
  return None if user_db and BRANCHES[key].is_locked(user_db) else user_db


def of(user_db, admin_db):
  """The branches that somebody gave them, for the eyes of an admin."""
  return [
    one for one in BRANCHES.values() if not one.top and one.has(user_db) and one.shows_to(admin_db)
  ]


def listens(user_db):
  return bool(user_db and user_db.active and user_db.admin and user_db.known_as == LISTENS)


def listener():
  """Whoever they all talk to, or None."""
  user_db = model.User.known(LISTENS)
  return user_db if listens(user_db) else None


###############################################################################
# On top of all of them
###############################################################################
class Ceo(Branch, key='ceo'):
  """The one who signs all of the contracts has one too, and there it is another admin who signs
  for the club (hiring.py)."""

  name = 'Διοίκηση'
  icon = '/p/img/logo.svg'
  title = 'CEO'
  room = 'admin_branches'
  fixed = True
  top = True
  nobody = 'Nobody. The admins run everything.'
  first = 'It isn’t given from here.'
  can = (
    'Δίνεις τις θέσεις και τις παίρνεις πίσω.',
    'Υπογράφεις κάθε συμβόλαιο από τη μεριά του club.',
    'Λες ποια θέση ψάχνει άνθρωπο.',
  )
  cannot = (
    'Στα δικά σου συμβόλαια υπογράφει για το club ένας άλλος admin.',
    'Τα Elo, οι κληρώσεις και τα σκορ βγαίνουν μόνα τους. Και για σένα.',
    'Το No. 1 δεν πάει μαζί με τη θέση. Κερδίζεται στο γήπεδο.',
  )
  asks = (
    'Διαβάζεις ως το τέλος ό,τι υπογράφεις.',
    'Το club συνεχίζει και όταν λείπεις. Γι’ αυτό υπάρχει πάντα και δεύτερος admin.',
    'Στο γήπεδο είσαι παίχτης σαν όλους.',
  )
  small = 'Η πατάτα στη σφραγίδα ήταν εδώ πριν από σένα.'

  def is_room(self, endpoint, args):
    """Nowhere: it is everything."""
    return False

  def has(self, user_db):
    return listens(user_db)

  def query(self):
    return [user_db] if (user_db := listener()) else []


class Admins(Ceo, key='admin'):
  """All of the others, on one sheet of paper with a signature each."""

  icon = 'shield-lock-fill'
  title = 'Admin'
  room = 'admin'
  nobody = 'Nobody but the CEO.'
  can = (
    'Ό,τι μπορεί όποιος έχει μια θέση το μπορείς κι εσύ, και ό,τι δεν έχει κανείς το τρέχεις εσύ.',
    'Δίνεις τις θέσεις και τις παίρνεις πίσω.',
    'Λες ποια θέση ψάχνει άνθρωπο.',
    'Διορθώνεις στοιχεία μελών, αγώνες και ό,τι μπήκε λάθος.',
    'Υπογράφεις για το club στα συμβόλαια του CEO.',
  )
  cannot = (
    'Τα Elo βγαίνουν από τα αποτελέσματα. Δεν τα γράφει κανείς.',
    'Τέταρτος admin δεν μπαίνει. Είναι πάντα δύο ή τρεις.',
  )
  asks = (
    'Βλέπεις email και τηλέφωνα. Μένουν εκεί που τα είδες.',
    'Όταν κάτι το έχει κάποιος, ρωτάς πρώτα εκείνον.',
    'Όταν λείπει ο CEO, το club συνεχίζει μαζί σου.',
  )
  small = 'Με μεγάλη δύναμη έρχονται και πολλά μηνύματα.'

  def has(self, user_db):
    return bool(user_db.active and user_db.admin and not listens(user_db))

  def query(self):
    return model.User.query(model.User.admin == True)  # noqa: E712


###############################################################################
# The clubs
###############################################################################
# What a captain has more than the others, in some of them: (can, cannot, asks).
MORE = {
  clubs.TENNIS: (
    (
      'Τρέχεις τα Slam: συμμετοχές, κλήρωση, wildcards, σκορ.',
      'Στους live αγώνες ορίζεις διαιτητή, διορθώνεις το σκορ και λες αν παίζονται ή τελείωσαν.',
      'Διαγράφεις όποιον live αγώνα δεν έπρεπε να υπάρχει, μαζί με το αποτέλεσμα.',
      'Ορίζεις το στοίχημα που συμφώνησαν δύο παίχτες.',
    ),
    (
      'Τα Elo βγαίνουν από τα αποτελέσματα. Δεν τα γράφει κανείς.',
      'Έναν παλιό αγώνα που δεν ήταν live τον διορθώνει μόνο ο admin.',
    ),
    (),
  ),
  clubs.POKER: (
    (
      'Στήνεις βραδιές και τρέχεις όποια θέλεις: παίχτες, μάρκες, οικοδεσπότης.',
      'Μοιράζεις τις περσόνες.',
      # Neither these nor the key are in the hands of the founders, who read this too
      # (poker_store.as_admin(), control/poker_news.py).
      'Κάνεις ό,τι κι ένας admin με κάθε βραδιά, κι αφού κλείσει: την ανοίγεις ξανά, τη σβήνεις, τη φέρνεις πίσω. Οι ιδρυτές όχι.',
      'Σε βραδιά με πρόσκληση είσαι καλεσμένος όπως όλοι. Μόλις πεις ναι, την τρέχεις κι εσύ.',
      'Έχεις το κλειδί της πίσω πόρτας: λες ποια ιστορία της Daily Peel βγαίνει έξω. Οι ιδρυτές δεν το έχουν.',
    ),
    (
      'Τα Elo βγαίνουν από τα αποτελέσματα. Δεν τα γράφει κανείς.',
      'Τις ιστορίες δεν τις γράφει κανείς. Βγαίνουν από όσα πατήσατε στο τραπέζι.',
    ),
    ('Ό,τι γίνεται κάτω μένει κάτω.', 'Πριν βγει μια ιστορία, ρωτάς όποιον είναι μέσα.'),
  ),
  clubs.CHESS: ((), ('Οι παρτίδες έρχονται από το chess.com. Δεν τις γράφει κανείς.',), ()),
  clubs.AGENTS: (('Αλλάζεις ή ακυρώνεις κάθε συνάντηση.',), (), ()),
  clubs.MARATHON: ((), ('Τα ρεκόρ έρχονται από τα ρολόγια. Δεν τα γράφει κανείς.',), ()),
  clubs.CYCLING: ((), ('Τα ρεκόρ έρχονται από τα ρολόγια. Δεν τα γράφει κανείς.',), ()),
  clubs.TRAILS: ((), ('Τα ρεκόρ έρχονται από τα ρολόγια. Δεν τα γράφει κανείς.',), ()),
  clubs.SNOW: (
    ('Λες αν είναι ανοιχτό κάθε βουνό, και αλλάζεις τιμές, παροχές και διαμονή στη σελίδα του.',),
    ('Το πότε και το πού το λέει όποιος έχει την Academy.',),
    (),
  ),
  clubs.BULLDOGS: (
    (
      'Γράφεις ποιο είναι το μαγαζί και πού. Το βλέπουν μόνο τα μέλη.',
      'Αλλάζεις ή ακυρώνεις κάθε μάζωξη, και διορθώνεις ποιοι ήταν.',
    ),
    ('Μάζωξη ανοίγει όποιος θέλει. Δεν ρωτάει κανέναν, ούτε εσένα.',),
    ('Το μαγαζί μένει μεταξύ μας.',),
  ),
  clubs.STUDIO: (
    (
      'Υπογράφεις μπάντες, και τους στέλνεις το πάσο τους στο WhatsApp. Ανεβάζουν μόνες τους όλους τους δίσκους τους.',
      'Ή τα ανεβάζεις εσύ για εκείνες: τραγούδια, εξώφυλλα, και πού παίζουν.',
      'Βγάζεις μια μπάντα από το Studio, αν το ζητήσει.',
    ),
    (
      'Πριν από το ναι της μπάντας δεν την ακούει και δεν τη βλέπει κανείς.',
      'Πώς βγαίνει στο Poures MTV το λέει όποιος έχει το κανάλι.',
    ),
    (
      'Η μουσική είναι της μπάντας. Όποτε τη ζητήσει πίσω, την παίρνει την ίδια στιγμή.',
      'Λεφτά δεν παίρνουμε από καμία μπάντα, και δεν της τάζουμε.',
    ),
  ),
}


# The same for the steps of their training.
MORE_STEPS = {
  clubs.TENNIS: (
    Step(
      'umpire',
      'Όρισε διαιτητή σε έναν live αγώνα',
      'Κάποιος πρέπει να κρατάει το σκορ, και λες εσύ ποιος.',
      tap=Tap(
        'Όρισε',
        'Διαιτητής',
        ((SPUD, 'Κάθεται ήδη στην καρέκλα.'), (CHIP, 'Ξέρει να μετράει ως το 40.')),
      ),
    ),
  ),
  clubs.POKER: (
    Step(
      'host',
      'Άλλαξε οικοδεσπότη σε μια βραδιά',
      'Αν κάποιος δεν μπορεί, η βραδιά περνάει σε άλλον με ένα πάτημα.',
      tap=Tap(
        'Όρισε',
        'Οικοδεσπότης',
        ((SPUD, 'Έχει τραπέζι για οχτώ.'), (CHIP, 'Φέρνει τις μάρκες.')),
      ),
    ),
  ),
  clubs.BULLDOGS: (
    Step(
      'evening',
      'Διόρθωσε ποιοι ήταν σε μια μάζωξη',
      'Κάποιος πάντα ξεχνάει να πατήσει το ποτήρι. Το πατάς εσύ, και γεμίζει.',
      tap=Tap(
        'Ήταν εκεί',
        'Το ποτήρι γέμισε',
        ((SPUD, 'Λέει ότι κέρασε.'), (CHIP, 'Δεν θυμάται τίποτα, άρα ήταν.')),
      ),
    ),
  ),
  clubs.STUDIO: (
    Step(
      'sign',
      'Υπόγραψε μια μπάντα',
      'Γράφεις πώς τη λένε και της στέλνεις το πάσο της. Τους δίσκους και τις συναυλίες τα φέρνει εκείνη.',
      tap=Tap('Υπόγραψέ την', 'Στο Studio', (('Οι Τηγανητές', 'Τρεις δίσκοι και μια φριτέζα.'),)),
    ),
  ),
}


# And for the small print of their contract.
SMALL = {
  clubs.TENNIS: 'Το δίχτυ δεν διαπραγματεύεται.',
  clubs.POKER: 'Αν μπλοφάρεις ότι το διάβασες, τα βλέπουμε.',
  clubs.CHESS: 'Κομμάτι που έπιασες, παίζεται. Το ίδιο και το στιλό.',
  clubs.AGENTS: 'Το συμβόλαιο το έγραψε AI. Το υπογράφει άνθρωπος.',
  clubs.MARATHON: 'Το συμβόλαιο έχει 42.195 λέξεις. Οι υπόλοιπες είναι στη διαδρομή.',
  clubs.CYCLING: 'Στην ανηφόρα αλλάζεις ταχύτητα, όχι γνώμη.',
  clubs.TRAILS: 'Το μονοπάτι βγάζει κάπου. Συνήθως.',
  clubs.SNOW: 'Υπογράφεις με τα γάντια, όπως βγει.',
  clubs.BULLDOGS: 'Τον πρώτο γύρο τον κερνάει η διοίκηση. Η διοίκηση είσαι εσύ.',
  clubs.STUDIO: 'Το συμβόλαιο γράφτηκε με την πρώτη. Οι άλλες λήψεις ήταν χειρότερες.',
  clubs.WARCRAFT: 'Όταν τελειώνεις κάτι, λες «Job’s done!».',
  'padel': 'Αν κάτι πάει στον τοίχο, συνεχίζουμε.',
  'beach-volley': 'Η άμμος στα παπούτσια είναι δική σου.',
  '3on3': 'Τα φάουλ τα λες εσύ. Εμείς σε πιστεύουμε.',
}


# And for what each is for (Branch.why).
WHY = {
  clubs.TENNIS: 'Το κυρίως πιάτο.',
  clubs.POKER: 'Μένει στο τραπέζι.',
  clubs.CHESS: 'Για να κάτσουμε να σκεφτούμε.',
  clubs.AGENTS: 'Για να δουλεύει το AI για εμάς.',
  clubs.MARATHON: '42,195 χλμ., γιατί τα 42 δεν έφταναν.',
  clubs.CYCLING: 'Το ίδιο, καθιστοί.',
  clubs.TRAILS: 'Πάλι το ίδιο, αλλά ανηφόρα.',
  clubs.SNOW: 'Επιτέλους, κατηφόρα.',
  clubs.BULLDOGS: 'Για να μένει ανοιχτή η παμπ.',
  clubs.STUDIO: 'Για να ακούγονται οι μπάντες μας.',
  clubs.WARCRAFT: 'Από εδώ ξεκίνησαν όλα.',
  'padel': 'Τένις, με τοίχους.',
  'beach-volley': 'Ένα δίχτυ και πολλή άμμος.',
  '3on3': 'Μισό γήπεδο μας φτάνει.',
}


class Club(Branch):
  """A club and its captain. The founders can do what the captain of any club does
  (clubs.runs)."""

  room = 'club_manage'
  fields = 'owns', 'clubs'
  first = 'It goes to one of its members, so invite somebody to the club first.'

  def __init__(self, key):
    super().__init__(key)
    icon, self.name = next((icon, name) for one, icon, name in clubs.CLUBS if one == key)
    self.icon = '/p/img/clubs/%s.svg' % icon
    self.title = captains.TITLES.get(key, captains.DEFAULT)[0]
    calls = key in clubs.BY_INVITATION
    can, cannot, asks = MORE.get(key, ((), (), ()))
    self.can = (
      *can,
      'Το τελευταίο ναι σε κάθε πρόσκληση είναι δικό σου, και βγάζεις μέλη.'
      if calls
      else 'Λες ναι ή όχι σε όποιον ζητάει να μπει, καλείς όποιον θέλεις και βγάζεις μέλη.',
      'Στέλνεις μήνυμα στα κινητά όλου του club.',
      'Βλέπεις το WhatsApp των μελών σου.',
      'Παραδίδεις το club σε άλλο μέλος, όποτε θέλεις.',
    )
    self.cannot = (
      *cannot,
      'Δεν βάζεις κανέναν χωρίς το δικό του ναι.',
      'Τα άλλα club τα έχουν άλλοι.',
      'Τα email των μελών τα βλέπουν μόνο οι admin.',
    )
    self.asks = (
      *asks,
      'Μια πρόσκληση δεν περιμένει για πάντα.'
      if calls
      else 'Όποιος είναι στην πόρτα περιμένει εσένα. Μην αργείς.',
      'Σε όλους γράφεις μόνο ό,τι αφορά όλους.',
      'Τα τηλέφωνα είναι για το club και για τίποτα άλλο.',
      'Δεν προλαβαίνεις; Παράδωσέ το. Δεν παρεξηγείται κανείς.',
    )
    self.small = SMALL.get(key, self.small)
    self.why = WHY.get(key, '')
    self.known = key not in clubs.CLOSED
    self.steps = (
      Step(
        'invite',
        'Πες ναι σε μια πρόσκληση',
        'Τα μέλη φέρνουν κόσμο, και το τελευταίο ναι είναι δικό σου.',
        tap=Tap('Έγκριση', 'Μέσα', ((SPUD, 'Έχει πρόσκληση και περιμένει στην πόρτα.'),)),
      )
      if calls
      else Step(
        'members',
        'Πες ναι σε κάποιον στην πόρτα',
        'Όποιος θέλει να μπει το ζητάει, και τον τελευταίο λόγο τον έχεις εσύ.',
        tap=Tap('Έγκριση', 'Μέσα', ((SPUD, 'Ζήτησε να μπει και περιμένει.'),)),
        at='#requests',
      ),
      Step(
        'message',
        'Γράψε σε όλο το club',
        'Χτυπάει στα κινητά όλων μαζί, οπότε γράφεις μόνο ό,τι αφορά όλους.',
        say='Σάββατο στις 8, ποιος έρχεται;',
        at='#send',
      ),
      *MORE_STEPS.get(key, ()),
    )

  def url(self):
    if self.key == clubs.POKER and self.holder():  # the office is somebody's
      return flask.url_for('poker_office')
    return self.members_url()

  def members_url(self):
    return flask.url_for(self.room, key=self.key)

  def is_room(self, endpoint, args):
    """Where its members are, and for Poker the office too."""
    if self.key == clubs.POKER and endpoint == 'poker_office':
      return True
    return endpoint == self.room and args.get('key') == self.key

  def place(self, step):
    return self.members_url() + step.at

  def has(self, user_db):
    return self.key in user_db.owns

  def query(self):
    return model.User.query(model.User.owns == self.key)

  def is_run_by(self, user_db):
    if self.key == clubs.POKER:  # only for whoever is in it
      return poker_store.runs_club(user_db)
    return super().is_run_by(user_db) or clubs.runs(user_db, self.key)

  def is_heard_by(self, user_db):
    return self.key not in poker_store.closed_clubs(user_db)

  def may_have(self, user_db):
    return super().may_have(user_db) and self.key in user_db.club_tags_keys()

  def put(self, user_db, on):
    inside = user_db.club_tags_keys()  # whoever gives it away stays in the club
    rest = [key for key in user_db.owns if key != self.key]
    user_db.owns = clubs.clean([*rest, self.key] if on else rest)
    user_db.clubs = clubs.clean(inside, owns=user_db.owns)


for _key in clubs.KEYS:
  BRANCHES[_key] = Club(_key)


###############################################################################
# The rest
###############################################################################
class Smash(Branch, key='stoixismash'):
  """What its owner does is in slips.py and in chips.py."""

  name = 'Stoixismash'
  icon = '/p/img/stoixismash.svg'
  room = 'smash_office'
  fields = ('owns_smash',)
  known = True
  can = (
    'Το μαγαζί έχει το όνομά σου.',
    'Υπογράφεις ποιος μπαίνει στο ρόστερ και βγάζεις όποιον θέλεις, εκτός από τους admin.',
    'Λες ως πότε ποντάρουν σε έναν live αγώνα.',
    'Σβήνεις ένα κουπόνι που μπήκε κατά λάθος, αν δεν είσαι μέσα εσύ.',
  )
  cannot = (
    'Τα ποσά και οι αποδόσεις βγαίνουν μόνα τους, και τον νικητή τον λέει ο αγώνας.',
    'Λεφτά δεν περνάνε από τα χέρια σου. Τα βρίσκουν οι δύο μεταξύ τους.',
    'Οι μάρκες είναι δωρεάν. Δεν πουλιούνται και δεν γίνονται ποτέ λεφτά.',
  )
  asks = (
    'Όποιος υπέγραψε το συμβόλαιο περιμένει εσένα. Μην αργείς.',
    'Σβήνεις ό,τι ήταν λάθος, όχι ό,τι χάθηκε.',
  )
  small = 'Αποδόσεις για το πόσο θα αντέξεις δεν δίνουμε.'
  why = 'Όλοι το ήξεραν από πριν.'
  steps = (
    Step(
      'sign',
      'Βάλε την υπογραφή σου',
      'Όποιος υπέγραψε το συμβόλαιο μπαίνει στο ρόστερ μόλις υπογράψεις κι εσύ.',
      tap=Tap('Υπογράφω', 'Στο ρόστερ', ((SPUD, 'Υπέγραψε και περιμένει.'),)),
      at='#roster',
    ),
    Step(
      'slip',
      'Σβήσε ένα κουπόνι που μπήκε κατά λάθος',
      'Σβήνεις ό,τι ήταν λάθος, όχι ό,τι χάθηκε.',
      tap=Tap('Σβήσε', 'Σβήστηκε', (('Κουπόνι του Πατάτα', 'Μπήκε δύο φορές.'),)),
    ),
  )

  def has(self, user_db):
    return bool(user_db.owns_smash)

  def query(self):
    return model.User.query(model.User.owns_smash == True)  # noqa: E712

  def put(self, user_db, on):
    user_db.owns_smash = on


class Academy(Branch, key='academy'):
  """Its owner, with the runners, the riders and the diplomas of whoever is in a box
  (diplomas.py). They have it in a place, and their signature opens the Academy there. Without
  an owner it is closed."""

  name = 'Poures Academy'
  icon = '/p/img/academy/mark.svg'
  room = 'academy_bench'
  fields = 'academy', 'academy_tennis'
  known = True
  nobody = 'Nobody, so the Academy is closed.'
  detail = 'The place'
  can = (
    'Είσαι ο γενικός διευθυντής σε ό,τι τρέχει και ό,τι κάνει πετάλι.',
    'Έχεις ένα φύλλο για κάθε δρομέα και κάθε ποδηλάτη: ρυθμοί, ρεκόρ, επόμενος στόχος.',
    'Φτιάχνεις το προφίλ τους: username, όνομα, γενέθλια, κινητό και Garmin.',
    'Βλέπεις ποιος ήρθε και πότε, και καλείς όποιον ταιριάζει στο τρέξιμο ή στο ποδήλατο.',
    'Λες ναι ή όχι σε όποιον ζητάει να μπει σε αυτά τα δύο.',
    'Φωνάζεις και όποιον δεν είναι εδώ, με μήνυμα στο WhatsApp. Ο σύνδεσμος ανοίγει για έναν μόνο, και όποιος πει ναι είναι μέσα.',
    'Λες πού πάμε και πότε: τρέξιμο, ποδήλατο, βουνό ή χιόνι. Όποιος είναι μέσα το λέει με ένα πάτημα.',
    'Γράφεις ό,τι θέλεις στον πίνακα της Academy, και βάζεις μια φωτογραφία της παρέας. Τα κατεβάζεις όποτε θέλεις.',
    'Λες με ποια άλλα club είμαστε φίλοι, και ποιοι είναι οι εξωτερικοί συνεργάτες μας σε καθένα.',
    'Υπογράφεις το σύμφωνο συνεργασίας με ένα φιλικό club, και το σταματάς όποτε θέλεις.',
    'Διαλέγεις ποιος αθλητής παίρνει δική του σελίδα, για κάτι καλό που έκανε.',
    'Τους στέλνεις μήνυμα στο WhatsApp, έτοιμο γραμμένο.',
    'Υπογράφεις τα διπλώματα, και μόνο εσύ. Χωρίς δίπλωμα κανείς δεν μπαίνει σε box, σε κανένα άθλημα.',
    'Προσλαμβάνεις για την ομάδα της Academy όποιον θέλεις, σε όποιο box κι αν είναι. Ό,τι στέλνεις εσύ έχει ήδη την υπογραφή σου.',
    'Λες και «όχι αυτή τη φορά», ή παίρνεις πίσω ένα δίπλωμα.',
  )
  cannot = (
    'Το τένις το έχει ο συνιδιοκτήτης, και όσο δεν υπάρχει, οι admin.',
    'Τη σελίδα ενός αθλητή τη δείχνει σε όλους μόνο όποιος την έχει.',
    'Κανείς δεν μπαίνει σε club χωρίς το δικό του ναι. Για τα άλλα club αποφασίζουν οι αρχηγοί τους.',
    'Από το box δεν βγάζεις κανέναν, ούτε χωρίς δίπλωμα. Αυτό το λέει μόνο ο παίχτης.',
    'Το email και η φωτογραφία τους δεν αλλάζουν από εδώ.',
    'Τη χρονιά που γεννήθηκε κάποιος δεν τη βλέπεις ούτε εσύ.',
    'Τα ρεκόρ έρχονται από τα ρολόγια. Δεν τα γράφει κανείς.',
  )
  asks = (
    'Οι στόχοι βγαίνουν από τα ρεκόρ. Τον τελευταίο λόγο τον έχεις εσύ.',
    'Όποιος έρχεται πρώτη φορά περιμένει ένα γεια, και όποιος κάνει ρεκόρ ένα μπράβο.',
    'Αν αλλάξει η ώρα ή το μέρος, άλλαξέ το εδώ. Το μαθαίνει όποιος είναι μέσα.',
    'Τον πίνακα τον διαβάζουν και όσοι δεν είναι από εμάς. Γράψε ό,τι θα έλεγες και μπροστά τους.',
    'Φίλους και συνεργάτες γράφεις μόνο όσους το ξέρουν κι εκείνοι.',
    'Στο προφίλ τους γράφεις μόνο ό,τι ξέρεις σίγουρα. Το μαθαίνουν, και το αλλάζουν αν θέλουν.',
    'Τα τηλέφωνα είναι για το club και για τίποτα άλλο.',
    'Όποιος υπέγραψε για δίπλωμα περιμένει και τη δική σου υπογραφή. Όποτε βρεις στιλό.',
  )
  small = 'Όποιος διάβασε ως εδώ έκανε ήδη ζέσταμα.'
  why = 'Όλοι από κάπου ξεκινάνε.'
  steps = (
    Step(
      'sheet',
      'Άνοιξε το φύλλο ενός αθλητή',
      'Ρυθμοί, ρεκόρ, επόμενος στόχος: όλα σε μία σελίδα.',
      tap=Tap('Άνοιξε το φύλλο', 'Επόμενος στόχος: 3:59:59', ((SPUD, 'Μαραθώνιος σε 4:12:00.'),)),
      at='#runners',
    ),
    Step(
      'hello',
      'Πες ένα γεια σε κάποιον που ήρθε',
      'Όποιος έρχεται πρώτη φορά σε περιμένει στην κορυφή. Διάλεξε πού ταιριάζει.',
      tap=Tap('Στο τρέξιμο', 'Η πρόσκληση έφυγε', ((SPUD, 'Ήρθε σήμερα.'), (CHIP, 'Ήρθε χθες.'))),
      at='#now',
    ),
    Step(
      'gaps',
      'Συμπλήρωσε ό,τι λείπει από ένα προφίλ',
      'Μόνο ό,τι ξέρεις σίγουρα, και όποτε βρεις χρόνο. Το μαθαίνουν ότι το έγραψες εσύ.',
      tap=Tap('Βάλε γενέθλια', '29 Φεβρουαρίου', ((SPUD, 'Κανείς δεν ξέρει πότε γιορτάζει.'),)),
      at='#gaps',
    ),
    Step(
      'bravo',
      'Στείλε ένα μπράβο',
      'Όποιος κάνει ρεκόρ περιμένει μια κουβέντα, και σε περιμένει ήδη γραμμένη.',
      say='Μπράβο για το ρεκόρ! Το είδα.',
      chat=True,
    ),
    Step(
      'diploma',
      'Υπόγραψε ένα δίπλωμα',
      'Όποιος θέλει να μπει σε box έχει ήδη υπογράψει. Λείπει μόνο η δική σου υπογραφή.',
      tap=Tap('Υπογράφω', 'Δίπλωμα Νο 1', ((SPUD, 'Θέλει να φωνάζει από την κερκίδα.'),)),
      at='#now',
    ),
  )

  def url(self):
    return flask.url_for(self.room) if academy_store.branch() else ''

  def has(self, user_db):
    return bool(academy.owned_place(user_db))

  def query(self):
    return model.User.query(model.User.academy > '')

  def detail_of(self, user_dbs):
    owner = BRANCHES['academy'].holder(user_dbs)
    return owner.academy if owner else ''

  def move(self, user_dbs, to_db, detail=''):
    owner = self.holder(user_dbs)
    place = academy.clean(detail) or self.detail_of(user_dbs)
    if owner:  # whoever has the tennis goes with them
      academy.sit(owner, place if to_db else '', False, user_dbs)
    if to_db and to_db is not owner:
      academy.sit(to_db, place, False, user_dbs)

  def moved(self):
    academy_store.forget()

  # Its pages know what waits there, and they import this module.
  def waits(self, user_db):
    return importlib.import_module('control.academy_now').waits(user_db)

  def waits_at(self):
    return self.url() + '#now'

  def told_of(self, things):
    return importlib.import_module('control.academy_now').told_of(things)


class AcademyTennis(Academy, key='academy-tennis'):
  """Its co-owner, with the tennis of the place that is open."""

  title = 'Συνιδιοκτήτης'
  name = 'Poures Academy: τένις'
  room = 'academy_courts'
  nobody = Branch.nobody
  first = 'It opens with the Academy, so give that to its owner first.'
  detail = ''
  can = (
    'Βλέπεις πώς παίζει ο καθένας αυτές τις μέρες και ποιοι πρέπει να παίξουν.',
    'Τους στέλνεις μήνυμα στο WhatsApp, έτοιμο γραμμένο.',
  )
  cannot = (
    'Το τρέξιμο και το ποδήλατο τα έχει ο ιδιοκτήτης.',
    'Τη βαθμολογία και τα Slam τα έχει ο αρχηγός στο Τένις.',
  )
  asks = ('Όποιος λείπει καιρό από το γήπεδο θέλει ένα μήνυμα.',)
  small = 'Τα μάτια στην μπάλα. Μετά στην υπογραφή.'
  why = 'Και με ρακέτα.'
  under = 'academy'
  waits, waits_at, told_of = Branch.waits, Branch.waits_at, Branch.told_of
  steps = (
    Step(
      'missing',
      'Γράψε σε κάποιον που λείπει',
      'Όποιος λείπει καιρό από το γήπεδο θέλει ένα μήνυμα.',
      say='Το γήπεδο ρωτάει πού είσαι. Παίζουμε;',
      chat=True,
      at='#players',
    ),
  )

  def has(self, user_db):
    return bool(user_db.academy and user_db.academy_tennis)

  def heirs(self, user_dbs):
    """Nobody while the Academy is closed, and never its owner: they have the other half."""
    owner = BRANCHES['academy'].holder(user_dbs)
    return [db for db in super().heirs(user_dbs) if db is not owner] if owner else []

  def move(self, user_dbs, to_db, detail=''):
    if to_db:
      academy.sit(to_db, '', True, user_dbs)  # nobody types the place twice
    elif partner := self.holder(user_dbs):
      academy.sit(partner, '', False, user_dbs)
