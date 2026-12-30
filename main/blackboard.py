"""The blackboard on the page of the Academy, where whoever runs it says something in front of
everybody (Lipis, 2026-12-30: "he runs that whole thing").

1. Whoever has the runners and the riders of the Academy writes on it right there on the page,
   and what they see is what the others get. It has their name under it, and the day.
2. There is room for one thing to say and for one photo of the crew, from Google Photos. The
   next one takes the place of the one before.
3. What it says is for everybody who opens the page. The photo is only for the crew, and nobody
   else hears that there is one.
4. What it says comes off by itself in two weeks: nobody wants to read last month's joke. It can
   be wiped before that, and it can come back. The photo stays, with its day on it.
5. No phone rings for any of it."""

from datetime import timedelta
import uuid

from google.appengine.ext import ndb

import model

ID = 'academy'  # there is one that is open (academy_store.branch), with one blackboard
LINE, ROWS = 160, 4  # letters and lines of what it says
LASTS = timedelta(days=14)
SIZES = 'full', 'small'  # of its photo: to look at, and for the page
# For whoever has nothing to say today.
IDEAS = [
  'Κάθε βήμα μετράει. Κι αυτά ως το ψυγείο.',
  'Μην κοιτάς πόσο μένει. Κοίτα πόσο έκανες.',
  'Βρέχει; Ωραία, δεν θα έχει ουρά.',
  'Ένας πάει γρήγορα. Όλοι μαζί πάμε για καφέ.',
  'Στην ανηφόρα δεν μιλάμε. Στην κατηφόρα λέμε ψέματα.',
  'Το πιο δύσκολο χιλιόμετρο είναι από τον καναπέ ως την πόρτα.',
  'Αργά ή γρήγορα φτάνουμε. Συνήθως αργά.',
  'Ο αέρας ήταν κόντρα. Και στο πήγαινε και στο έλα.',
  'Τα πόδια λένε «φτάνει». Πότε είπαν και τίποτα άλλο;',
  'Σήμερα χαλαρά. Έτσι λέγαμε και χθες.',
  'Κανείς δεν μετάνιωσε που ήρθε. Ρώτα όποιον έμεινε σπίτι.',
  'Το ’χεις. Κι αν δεν το ’χεις, το ’χουμε μαζί.',
]


def read():
  return model.Blackboard.get_by_id(ID) or model.Blackboard(id=ID)


@ndb.transactional()
def _change(step):
  """step() changes it as it is at this moment."""
  board_db = model.Blackboard.get_by_id(ID, use_cache=False) or model.Blackboard(id=ID)
  step(board_db)
  board_db.put()


###############################################################################
# What it says
###############################################################################
def clean(text):
  """What they typed, in as many lines as there is room for."""
  lines = [' '.join(line.split()) for line in (text or '').splitlines()]
  return '\n'.join([line for line in lines if line][:ROWS])[:LINE].strip()


def last(board_db, now):
  """What was written on it last, even if it was wiped, until its two weeks are over."""
  is_there = board_db.line and board_db.line_at and now - board_db.line_at < LASTS
  return board_db.line if is_there else ''


def says(board_db, now):
  return '' if board_db.wiped else last(board_db, now)


def write(by_db, text, now):
  """In the place of what it says. Returns whether there was something to write."""
  line = clean(text)
  if line:
    _change(lambda db: db.populate(line=line, line_by=by_db.key, line_at=now, wiped=False))
  return bool(line)


def wipe(wiped=True):
  """wiped=False brings it back, with the name and the day that it had."""
  _change(lambda db: db.populate(wiped=wiped))


###############################################################################
# Its photo
###############################################################################
def _image_keys(version):
  return [ndb.Key(model.BlackboardImage, '%s-%s' % (version, size)) for size in SIZES]


def hang(by_db, images, size, day):
  """A photo of the crew, in the place of the one before. images: the JPEGs of SIZES. size: of
  the first one, in pixels. day: when it was taken."""
  version, (width, height) = uuid.uuid4().hex, size
  # The images first: a photo that is there can always be shown.
  images = zip(_image_keys(version), images, strict=True)
  ndb.put_multi([model.BlackboardImage(key=key, data=data) for key, data in images])
  _swap(photo=version, photo_by=by_db.key, photo_day=day, width=width, height=height)


def take_down():
  _swap(photo='', photo_by=None, photo_day=None, width=None, height=None)


def _swap(**photo):
  before = []

  def step(board_db):
    before[:] = [board_db.photo]
    board_db.populate(**photo)

  _change(step)
  ndb.delete_multi([key for version in before if version for key in _image_keys(version)])


def image(version, size):
  """The JPEG of the photo that is up in one of SIZES, None for any other."""
  if not version or read().photo != version:
    return None
  image_db = model.BlackboardImage.get_by_id('%s-%s' % (version, size))
  return image_db and image_db.data


###############################################################################
# When a member goes
###############################################################################
def forget(user_keys, kept=None):
  """These members are gone, and so is what they put there. Or they are one with somebody else
  from now on: kept is that one's key."""
  user_keys, board_db = set(user_keys), read()
  if board_db.photo_by in user_keys and not kept:
    take_down()
  if not user_keys & {board_db.line_by, board_db.photo_by}:
    return

  def step(board_db):
    if board_db.line_by in user_keys:
      board_db.populate(line_by=kept, line=board_db.line if kept else '')
    if board_db.photo_by in user_keys:
      board_db.photo_by = kept

  _change(step)
