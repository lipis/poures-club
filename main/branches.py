"""Who runs what (Lipis, 2026-12-30: "who runs what ... full control and like concrete rules
what they can do ... and have that in their pages as well").

1. A branch is a part of Poures Club that somebody runs without being an admin: a club and its
   captain, Stoixismash, the runners of the Academy. One person has it. An admin can do whatever
   its rules let them do, so while nobody has it the admins run it. (The Academy calls the
   places where it is its branches too: academy.py.)
2. Every branch has rules: what they can do, what isn't theirs and what we ask of them. They say
   what the code does, so the two of them change together, and nobody has a switch for it.
3. The admins give a branch to somebody, move it and take it back (control/branch.py). Whoever
   gets one hears it ten minutes later: what was a slip was never said.
4. The same rules are in the room that they run it from (macro/branch.html). They stay open
   there until they say that they have read them, and are open again once a rule changes. The
   way in is a door on its own page, for them and for the admins.
5. In there they also have a line to LISTENS ("Just a simple thing to talk to me"): what is
   missing, what happened. It rings on the phone and gets a line back. It is between the two of
   them, so the other admins don't hear of it (branch_talk.py).

A new branch is a class with its rules, here or next to its pages, and nothing else. Its key in
User.branches says whose it is, runs() who may, {{branch.card(key)}} is what goes in its room and
{{branch.door(key)}} on its page."""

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
  fields = ('branches',)  # of the User, where it says whose it is
  # For the admins, in English like the rest of their pages: how it is without anybody, what
  # comes first when nobody can have it yet, and what they type to give it.
  nobody = 'Nobody. The admins run it.'
  first = 'There is nobody to give it to yet.'
  detail = ''
  # It goes with something else that they have, so nobody gives it or takes it back from here.
  # first says what that is.
  fixed = False

  def __init_subclass__(cls, key=None):
    super().__init_subclass__()
    if key:
      BRANCHES[key] = cls(key)

  def __init__(self, key):
    self.key = key

  def url(self):
    """Where they run it from, '' while there is no such page."""
    return flask.url_for(self.room)

  #############################################################################
  # Whose it is
  #############################################################################
  def has(self, user_db):
    return self.key in user_db.branches

  def query(self):
    """Whoever may have it."""
    return model.User.query(model.User.branches == self.key)

  def holder(self, user_dbs=None):
    """Whoever has it, None while nobody does. user_dbs: everybody, for whoever has them."""
    user_dbs = self.query() if user_dbs is None else user_dbs
    return next((db for db in user_dbs if db.active and self.has(db)), None)

  def has_key(self, user_db):
    """Whoever has it, and the admins: they find the door of its room on its page."""
    if not user_db or not user_db.active:
      return False
    return self.has(user_db) or bool(user_db.admin and self.shows_to(user_db))

  def is_run_by(self, user_db):
    """Whoever may do what its rules say."""
    return self.has_key(user_db)

  def shows_to(self, admin_db):
    """Whether an admin has anything to do with it. For the rest there is no such branch."""
    return True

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
  def edition(self):
    """Another number for every other set of rules."""
    return zlib.crc32('\n'.join([*self.can, *self.cannot, *self.asks]).encode())

  def read_on(self, user_db):
    """The day that they said they had read these. None before that, and once a rule changes."""
    edition, day = user_db.rules_read.get(self.key) or (None, None)
    return date.fromisoformat(day) if edition == self.edition else None

  def read_before(self, user_db):
    """Whether they had read the ones that were there before these."""
    return self.key in user_db.rules_read and not self.read_on(user_db)

  def read(self, user_db, day):
    """The caller saves."""
    user_db.rules_read = {**user_db.rules_read, self.key: [self.edition, day.isoformat()]}


def runs(user_db, key):
  """Whether somebody may do what the rules of a branch say."""
  return BRANCHES[key].is_run_by(user_db)


def holder(key):
  """Whoever has it, or None."""
  return BRANCHES[key].holder()


def of(user_db, admin_db):
  """The branches that are theirs, for the eyes of an admin."""
  return [one for one in BRANCHES.values() if one.has(user_db) and one.shows_to(admin_db)]


def listens(user_db):
  return bool(user_db and user_db.active and user_db.admin and user_db.username == LISTENS)


def listener():
  """Whoever they all talk to, or None."""
  user_db = model.User.get_by('username', LISTENS)
  return user_db if listens(user_db) else None


###############################################################################
# The clubs
###############################################################################
# What a captain has more than the others, in some of them: (can, cannot, asks).
MORE = {
  clubs.TENNIS: (
    (
      'Τρέχεις τα Slam: συμμετοχές, κλήρωση, wildcards, σκορ.',
      'Στους live αγώνες ορίζεις διαιτητή, διορθώνεις το σκορ και λες αν παίζονται ή τελείωσαν.',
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
      # Not in the hands of the founders (control/poker_news.py), who read this too.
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
  clubs.BULLDOGS: (
    (
      'Γράφεις ποιο είναι το μαγαζί και πού. Το βλέπουν μόνο τα μέλη.',
      'Αλλάζεις ή ακυρώνεις κάθε μάζωξη, και διορθώνεις ποιοι ήταν.',
    ),
    ('Μάζωξη ανοίγει όποιος θέλει. Δεν ρωτάει κανέναν, ούτε εσένα.',),
    ('Το μαγαζί μένει μεταξύ μας.',),
  ),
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

  def url(self):
    if self.key == clubs.POKER and self.holder():  # the office is somebody's
      return flask.url_for('poker_office')
    return flask.url_for(self.room, key=self.key)

  def has(self, user_db):
    return self.key in user_db.owns

  def query(self):
    return model.User.query(model.User.owns == self.key)

  def is_run_by(self, user_db):
    if self.key == clubs.POKER:  # only for whoever is in it
      return poker_store.runs_club(user_db)
    return super().is_run_by(user_db) or clubs.runs(user_db, self.key)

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

  def has(self, user_db):
    return bool(user_db.owns_smash)

  def query(self):
    return model.User.query(model.User.owns_smash == True)  # noqa: E712

  def put(self, user_db, on):
    user_db.owns_smash = on


class Academy(Branch, key='academy'):
  """Its owner, with the runners and the riders. They have it in a place, which opens the
  Academy there, and without an owner it is closed."""

  name = 'Poures Academy'
  icon = '/p/img/academy/mark.svg'
  room = 'academy_bench'
  fields = 'academy', 'academy_tennis'
  nobody = 'Nobody, so the Academy is closed.'
  detail = 'The place'
  can = (
    'Είσαι ο γενικός διευθυντής σε ό,τι τρέχει και ό,τι κάνει πετάλι.',
    'Έχεις ένα φύλλο για κάθε δρομέα και κάθε ποδηλάτη: ρυθμοί, ρεκόρ, επόμενος στόχος.',
    'Φτιάχνεις το προφίλ τους: παρατσούκλι, όνομα, γενέθλια, κινητό και Garmin.',
    'Βλέπεις ποιος ήρθε και πότε, και καλείς όποιον ταιριάζει στο τρέξιμο ή στο ποδήλατο.',
    'Λες ναι ή όχι σε όποιον ζητάει να μπει σε αυτά τα δύο.',
    'Φωνάζεις και όποιον δεν είναι εδώ, με μήνυμα στο WhatsApp. Ο σύνδεσμος ανοίγει για έναν μόνο, και όποιος πει ναι είναι μέσα.',
    'Λες πού πάμε και πότε: τρέξιμο, ποδήλατο ή βουνό. Όποιος είναι μέσα το λέει με ένα πάτημα.',
    'Γράφεις ό,τι θέλεις στον πίνακα της Academy, και βάζεις μια φωτογραφία της παρέας. Τα κατεβάζεις όποτε θέλεις.',
    'Τους στέλνεις μήνυμα στο WhatsApp, έτοιμο γραμμένο.',
  )
  cannot = (
    'Το τένις το έχει ο συνιδιοκτήτης, και όσο δεν υπάρχει, οι admin.',
    'Κανείς δεν μπαίνει σε club χωρίς το δικό του ναι. Για τα άλλα club αποφασίζουν οι αρχηγοί τους.',
    'Το email και η φωτογραφία τους δεν αλλάζουν από εδώ.',
    'Τη χρονιά που γεννήθηκε κάποιος δεν τη βλέπεις ούτε εσύ.',
    'Τα ρεκόρ έρχονται από τα ρολόγια. Δεν τα γράφει κανείς.',
  )
  asks = (
    'Οι στόχοι βγαίνουν από τα ρεκόρ. Τον τελευταίο λόγο τον έχεις εσύ.',
    'Όποιος έρχεται πρώτη φορά περιμένει ένα γεια, και όποιος κάνει ρεκόρ ένα μπράβο.',
    'Αν αλλάξει η ώρα ή το μέρος, άλλαξέ το εδώ. Το μαθαίνει όποιος είναι μέσα.',
    'Τον πίνακα τον διαβάζουν και όσοι δεν είναι από εμάς. Γράψε ό,τι θα έλεγες και μπροστά τους.',
    'Στο προφίλ τους γράφεις μόνο ό,τι ξέρεις σίγουρα. Το μαθαίνουν, και το αλλάζουν αν θέλουν.',
    'Τα τηλέφωνα είναι για το club και για τίποτα άλλο.',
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
  waits, waits_at, told_of = Branch.waits, Branch.waits_at, Branch.told_of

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
