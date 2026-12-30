"""What was here long before the oldest year of a family (family_years.py): the line of the years
goes on under it, dotted, down to the dinosaurs. The deeper on the page, the longer ago.

Each of them is next to whoever is looking, and both are as big as they really are compared to
each other. A bird knows the way, because it is a dinosaur too, and they are still here. That is
how it is told: who they were and how long ago, and nothing about an end.

How long all of that is nobody can imagine, so it is told as one day too, which starts with the
first dinosaurs and ends now.

The numbers are those of the Natural History Museum in London (nhm.ac.uk/discover/dino-directory).
The drawings are in static/img/family/dinosaurs/, from the tail to the nose, so that a picture is
exactly as wide as the animal was long. How it looks is in family-deep.css, and what a tap does
in site/dinosaurs.ts.

Plain module: no App Engine imports. Tests in tests/family_deep_test.py.
"""

from collections import namedtuple

# metres: from the tail to the nose. means: what its name says, word by word.
Dinosaur = namedtuple('Dinosaur', 'key name metres means fact')
# ago: millions of years. remark: what is worth knowing of all that time, or none.
Age = namedtuple('Age', 'ago dinosaurs remark')

AGES = (
  Age(
    66,
    (
      Dinosaur(
        't-rex',
        'Τυραννόσαυρος',
        12,
        'τύραννος + σαύρα',
        'Είχε 60 δόντια. Τα μεγάλα ήταν σαν μπανάνες: 20 εκατοστά.',
      ),
      Dinosaur(
        'triceratops',
        'Τρικεράτωπας',
        9,
        'τρία + κέρατα + όψη',
        'Τρία κέρατα στο πρόσωπο, και έτρωγε μόνο χόρτα.',
      ),
    ),
    'Ο Τυραννόσαυρος είναι πιο κοντά σε εμάς παρά στον Στεγόσαυρο.',
  ),
  Age(
    150,
    (
      Dinosaur(
        'brachiosaurus',
        'Βραχιόσαυρος',
        22,
        'βραχίονας + σαύρα',
        'Ψηλός σαν τετραώροφη πολυκατοικία.',
      ),
      Dinosaur(
        'stegosaurus',
        'Στεγόσαυρος',
        9,
        'στέγη + σαύρα',
        'Μακρύς σαν λεωφορείο, με μυαλό σαν δαμάσκηνο.',
      ),
    ),
    '',
  ),
  Age(
    230,
    (
      Dinosaur(
        'eoraptor',
        'Ηωράπτορας',
        1.2,
        'αυγή + άρπαγας',
        'Από τους πρώτους δεινόσαυρους. Δέκα κιλά όλος κι όλος.',
      ),
    ),
    '',
  ),
)
FIRST = AGES[-1].ago
DAY = 24 * 60 * 60  # seconds

# How tall somebody is by then, in metres, more or less: until that birthday.
TALL = ((3, 0.9), (6, 1.1), (9, 1.3), (13, 1.45), (16, 1.65))
GROWN = 1.72
ROOM = 1.4  # metres around the two of them, at least


def tall(age):
  return next((metres for until, metres in TALL if age is not None and age < until), GROWN)


def wide(dinosaur):
  """How many metres of ground there are in its picture: enough for somebody next to it."""
  return dinosaur.metres * 1.16 + ROOM


def clock(ago):
  """When it was, if all of it was one day: '17:07'."""
  minutes = int(DAY / 60 * (1 - ago / FIRST))
  return '%02d:%02d' % divmod(minutes, 60)


def seconds(years):
  """How long so many years are in that day."""
  return DAY * years / (FIRST * 1e6)
