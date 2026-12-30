"""The theatre of the crooked house (family_crooked.py): /family/stage/.

Whoever is small in the house is on stage, and there are three things to it:

- The dressing room. They make up who they are out of three rows of costumes, with their own
  face in it: who (WHO), what they do (WHAT) and what they hold (HOLDS). Of the three their
  part is named as well: a bat, a ballerina, with a magic wand. Whoever does up their room
  (family.does_up) gives a hand here too, and it saves itself.
- The play. It is a row of acts, and each plays inside the one before it: on the television
  of the parlour there is the kitchen, in the oven of the kitchen the woods, and so on (SETS).
  The last act is always the theatre itself, with everybody else of the family up in its boxes
  (SEATS). From there it goes all the way out again, to where it began.
- Whoever keeps the house writes it, act by act. Until they do there is a first one, for as
  many as are on stage (first_play). In every play there is also somebody furry (GUEST), who
  says the things that nobody else would.

A play is {'title': …, 'acts': [{'set': a key of SETS, 'lines': [[who, what], …]}, …]}. who is
the id of somebody small, GUEST, ALL, or DANCE, and then what is a key of DANCES. read() lets
in nothing else, and fit() is the same play for whoever is small in the house by now.

No App Engine imports here. The pages are in control/family_stage.py, the drawings in
macro/family_stage.html and macro/family_sets.html, and the show itself, with the way from one
act into the next, is in site/family-show.ts. Tests in tests/family_stage_test.py.
"""

from collections import namedtuple

GUEST, ALL, DANCE = 'guest', 'all', 'dance'

STARS = 5  # on stage: more of them don't fit on a phone
ACTS = 8
LINES = 16  # of an act
TITLE, SAID, CALLED = 60, 160, 40  # letters: of the title, a line, and what a part is called

# name: as it is said in the name of a part, "a bat, a ballerina, with a magic wand".
Piece = namedtuple('Piece', 'key name')
WHO = (
  Piece('bat', 'νυχτερίδα'),
  Piece('owl', 'κουκουβάγια'),
  Piece('cat', 'γάτα'),
  Piece('witch', 'μάγισσα'),
  Piece('queen', 'βασίλισσα'),
  Piece('monster', 'τέρας'),
  Piece('pumpkin', 'κολοκύθα'),
  Piece('spider', 'αράχνη'),
)
WHAT = (
  Piece('ballet', 'μπαλαρίνα'),
  Piece('detective', 'ντετέκτιβ'),
  Piece('rock', 'ροκ σταρ'),
  Piece('chef', 'σεφ'),
  Piece('astronaut', 'αστροναύτης'),
  Piece('acrobat', 'ακροβάτης'),
  Piece('maestro', 'μαέστρος'),
  Piece('director', 'σκηνοθέτης'),
)
HOLDS = (
  Piece('wand', 'με μαγικό ραβδί'),
  Piece('torch', 'με φακό'),
  Piece('violin', 'με βιολί'),
  Piece('ladle', 'με κουτάλα'),
  Piece('frog', 'με βάτραχο'),
  Piece('umbrella', 'με ομπρέλα'),
  Piece('broom', 'με σκούπα'),
  Piece('clapper', 'με κλακέτα'),
)
ROWS = {'who': WHO, 'what': WHAT, 'holds': HOLDS}

# How the drawings are measured: from the middle of the line where the wall meets the floor,
# to the right and down, so what is on the wall is above 0. A phone shows 300 to each side.
# door: where the next act plays, with its round corners. hides: where a key can be.
Door = namedtuple('Door', 'x y wide tall round')
Set = namedtuple('Set', 'key icon name door hides')
SETS = (
  Set(
    'parlour',
    '📺',
    'Το σαλόνι',
    Door(2, -394, 182, 146, 20),
    ((-236, -238), (-98, -330), (72, -92)),
  ),
  Set(
    'kitchen',
    '🍲',
    'Η κουζίνα',
    Door(-238, -386, 214, 142, 8),
    ((56, -346), (172, -196), (236, -332)),
  ),
  Set(
    'woods',
    '🌲',
    'Το δάσος',
    Door(-102, -406, 204, 176, 10),
    ((-228, -400), (236, -40), (-240, -160)),
  ),
  Set(
    'moon',
    '🚀',
    'Το φεγγάρι',
    Door(12, -402, 196, 168, 22),
    ((-160, -250), (110, -120), (-236, -30)),
  ),
  Set(
    'sea', '🐙', 'Ο βυθός', Door(-216, -392, 192, 142, 34), ((-190, -40), (224, -300), (60, -150))
  ),
)
THEATRE = Set('theatre', '🎭', 'Το θέατρο', None, ())
SETS_BY_KEY = {one.key: one for one in SETS}

# Where the faces of the rest are: the boxes near the middle first, and of them the low ones.
SEATS = tuple((side * (46 + 92 * n), y) for n in range(8) for y in (-196, -356) for side in (-1, 1))

Dance = namedtuple('Dance', 'key icon name')
DANCES = (
  Dance('ballet', '🩰', 'Μπαλέτο'),
  Dance('tango', '🌹', 'Τανγκό'),
  Dance('wild', '🤪', 'Τρελός χορός'),
)
DANCES_BY_KEY = {one.key: one for one in DANCES}

# A number is whoever of the small ones it is, the first one 0.
FIRST_TITLE = 'Μια ταινία μέσα σε μια ταινία'
FIRST = (
  (
    'parlour',
    (
      (0, 'Νύχτωσε! Τι θα παίξουμε;'),
      (GUEST, 'Κρυφτό! Εγώ κρύφτηκα ήδη.'),
      (1, 'Μα σε βλέπουμε.'),
      (GUEST, 'Αποκλείεται. Έχω κλείσει τα μάτια μου.'),
      (0, 'Κοίτα! Είμαστε μέσα στην τηλεόραση!'),
    ),
  ),
  (
    'kitchen',
    (
      (1, 'Σούπα της νύχτας! Τρία αστέρια, λίγη ομίχλη και μία κάλτσα.'),
      (GUEST, 'Η κάλτσα είναι δική μου.'),
      (0, 'Θέλει ανακάτεμα με τανγκό, αλλιώς κολλάει.'),
      (DANCE, 'tango'),
      (1, 'Περίεργο. Μέσα στον φούρνο έχει δάσος.'),
    ),
  ),
  (
    'woods',
    (
      (0, 'Σσσς! Το δάσος ακούει.'),
      (GUEST, 'Φοβάμαι το σκοτάδι.'),
      (1, 'Μα εσύ είσαι το τέρας!'),
      (GUEST, 'Γι’ αυτό. Ξέρω ποιοι κυκλοφορούν.'),
      (0, 'Το δέντρο έχει πόρτα. Και μέσα είναι το φεγγάρι!'),
    ),
  ),
  (
    'moon',
    (
      (1, 'Φτάσαμε! Από εδώ το σπίτι μας φαίνεται ίσιο.'),
      (GUEST, 'Πού είναι το τυρί;'),
      (0, 'Εδώ πηδάς σήμερα και κατεβαίνεις αύριο. Χορεύουμε;'),
      (DANCE, 'wild'),
      (1, 'Στον πύραυλο έχει κόσμο. Μας κοιτάζουν όλοι!'),
    ),
  ),
  (
    'theatre',
    (
      (0, 'Ώστε ήταν όλα θέατρο!'),
      (1, 'Κι αυτοί εκεί ψηλά ποιοι είναι;'),
      (GUEST, 'Η οικογένεια! Γεια σας! Φέρατε τυρί;'),
      (ALL, 'Σας ευχαριστούμε!'),
    ),
  ),
)


def costume_of(kept, place):
  """What somebody small wears, {row: key}. kept: as it was saved, 'bat ballet wand'. Until
  they have been in the dressing room each has one of their own, by their place."""
  picked = dict(zip(ROWS, (kept or '').split()))
  return {
    row: picked[row] if picked.get(row) in {one.key for one in pieces} else pieces[place % 8].key
    for row, pieces in ROWS.items()
  }


def worn(picked):
  """How it is saved, or None when there is no such costume."""
  keys = [picked.get(row) for row in ROWS]
  if any(key not in {one.key for one in pieces} for key, pieces in zip(keys, ROWS.values())):
    return None
  return ' '.join(keys)


def names_of(costume):
  """{row: what it is called}, for the name of a part."""
  return {
    row: next(one.name for one in pieces if one.key == costume[row]) for row, pieces in ROWS.items()
  }


def first_play(stars, say=str):
  """What they play until somebody has written something. stars: ids. say: in what language."""
  by = lambda who: str(stars[who % len(stars)]) if isinstance(who, int) else who
  return {
    'title': say(FIRST_TITLE),
    'acts': [
      {'set': key, 'lines': [[by(who), what if who == DANCE else say(what)] for who, what in lines]}
      for key, lines in FIRST
    ],
  }


def _line(one, whose):
  """A line as it is kept, or None for anything else."""
  if not (isinstance(one, list) and len(one) == 2 and all(isinstance(part, str) for part in one)):
    return None
  who, what = one[0], ' '.join(one[1].split())[:SAID].strip()
  if who == DANCE:
    return [who, what] if what in DANCES_BY_KEY else None
  return [who, what] if what and who in {GUEST, ALL, *whose} else None


def read(sent, stars):
  """A play as somebody has written it, or None when it is not one. Lines that nobody can say
  are left out, and the last act is always the theatre."""
  if not isinstance(sent, dict) or not isinstance(sent.get('acts'), list):
    return None
  title, whose = sent.get('title'), {str(star) for star in stars}
  acts = []
  for act in sent['acts'][: ACTS + 1]:
    if not isinstance(act, dict) or not isinstance(act.get('lines'), list):
      return None
    if act.get('set') not in SETS_BY_KEY and act.get('set') != THEATRE.key:
      return None
    lines = [line for line in (_line(one, whose) for one in act['lines'][:LINES]) if line]
    acts.append({'set': act['set'], 'lines': lines})
  last = next((act for act in acts if act['set'] == THEATRE.key), {'set': THEATRE.key, 'lines': []})
  acts = [act for act in acts if act['set'] != THEATRE.key][:ACTS]
  if not acts:
    return None
  title = ' '.join(title.split())[:TITLE].strip() if isinstance(title, str) else ''
  return {'title': title or FIRST_TITLE, 'acts': [*acts, last]}


def fit(play, stars):
  """A play for whoever is small in the house now: what somebody said who isn't there any more
  is for the first of them."""
  whose = {str(star) for star in stars} | {GUEST, ALL, DANCE}
  first = str(stars[0])
  return {
    **play,
    'acts': [
      {**act, 'lines': [[who if who in whose else first, what] for who, what in act['lines']]}
      for act in play['acts']
    ],
  }
