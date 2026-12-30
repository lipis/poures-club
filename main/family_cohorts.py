"""The generations by their names, for the family (family.py): Boomers, Gen X, Millennials
and the rest. Each has the years it was born in, why it is called that, what it grew up
with, and what the others had better know about it.

Where one ends and the next one begins is nobody's law. The years here are those that most
people use: of the Pew Research Center down to Gen Z, and of Mark McCrindle, who gave them
their names, for the two after it. Whose somebody is comes out of their birthday, and
nothing about it is saved.

A floor of the house is a generation too (family.generations()), but of another kind:
parents, and under them their children. There can be more than one of these on it. So here
and in the code they are cohorts, and on the pages they are generations.

Everybody has theirs on their card in the house (macro/family.html), and from there it is
one tap to /family/generations/, with a card for each. The old thing on each of those plays
when it is tapped (site/family-cohorts.ts).

No App Engine imports here; tests in tests/family_cohorts_test.py.
"""

from collections import namedtuple

import family_clock

# first, last: the years they were born in. look: the wall of their card (family-clock.css,
# family-cohorts.css). one: what a single one of them is called, when that isn't the name of
# them all. grew: [(emoji, what they had)]. writes, how and at: a message of theirs, what it
# looks like and the time on it. means: the same for everybody else. power, weak, win: what
# they are good at, what they are not, and how to win them over. says: what is heard when
# their thing plays.
Cohort = namedtuple(
  'Cohort', 'key icon name one first last look why grew writes how at means power weak win says'
)

ALL = (
  Cohort(
    'silent',
    '📻',
    'Σιωπηλή γενιά',
    '',
    1928,
    1945,
    'pendulum',
    'Μεγάλωσαν σε δύσκολα χρόνια. Δούλευαν πολύ κι έλεγαν λίγα.',
    (
      ('📻', 'Ένα ραδιόφωνο για όλη τη γειτονιά'),
      ('🪀', 'Παιχνίδια που τα έφτιαχναν μόνοι τους'),
      ('✉️', 'Γράμματα που ταξίδευαν εβδομάδες'),
    ),
    'Είμαι καλά και το αυτό επιθυμώ και δι’ υμάς.',
    'letter',
    '3-3-1951',
    'Είμαι καλά, εσύ; Έτσι άρχιζε κάθε γράμμα.',
    'Φτιάχνουν ό,τι χαλάει και δεν πετάνε τίποτα.',
    'Φαγητό που έμεινε στο πιάτο.',
    'Κάτσε δίπλα τους και ζήτα μια ιστορία.',
    'Εδώ Αθήνα!',
  ),
  Cohort(
    'boomers',
    '☎️',
    'Baby Boomers',
    'Baby boomer',
    1946,
    1964,
    'flaps',
    'Μετά τον πόλεμο γεννήθηκαν πάρα πολλά μωρά μαζί: μπουμ!',
    (
      ('☎️', 'Ένα τηλέφωνο για όλο το σπίτι'),
      ('📺', 'Ασπρόμαυρη τηλεόραση, με δύο κανάλια'),
      ('🎶', 'Δίσκους στο πικάπ και χορό στο σαλόνι'),
    ),
    'ΚΑΛΗΜΕΡΑ ΧΡΥΣΟ ΜΟΥ!!! 🌹☕🌹 ΝΤΥΣΟΥ ΚΑΛΑ',
    'chat',
    '06:12',
    'Δεν σου φωνάζουν. Απλώς έμειναν τα κεφαλαία.',
    'Ξέρουν δέκα τηλέφωνα απ’ έξω.',
    'Οι κωδικοί. Όλοι οι κωδικοί.',
    'Πάρ’ τους τηλέφωνο. Τα μηνύματα δεν πιάνονται.',
    'Ντριιιν!',
  ),
  Cohort(
    'x',
    '📼',
    'Γενιά Χ',
    '',
    1965,
    1980,
    'neon',
    'Κανείς δεν ήξερε πώς να τους πει. Κι έμεινε το Χ.',
    (
      ('📼', 'Κασέτες που τις γύριζαν με το μολύβι'),
      ('🕹️', 'Ουφάδικα με κέρματα'),
      ('🚲', 'Παιχνίδι στον δρόμο μέχρι να νυχτώσει'),
    ),
    'οκ...',
    'chat',
    '22:40',
    'Δεν νευρίασαν. Έτσι γράφουν.',
    'Ήταν το τηλεκοντρόλ του σπιτιού: σήκω κι άλλαξε κανάλι!',
    'Τα μικρά γράμματα. Δες πόσο μακριά κρατάνε το κινητό.',
    'Ρώτα τους τι τραγούδια έγραφαν στις κασέτες.',
    'Φρρρτ… κλακ!',
  ),
  Cohort(
    'millennials',
    '💾',
    'Millennials',
    'Millennial',
    1981,
    1996,
    'radio',
    'Millennium θα πει χιλιετία: μεγάλωναν όταν ήρθε το 2000. Τους λένε και Γενιά Υ.',
    (
      ('🐍', 'Φιδάκι στο κινητό με τα κουμπιά'),
      ('🌐', 'Ίντερνετ που σφύριζε κι έκλεινε το τηλέφωνο'),
      ('🐣', 'Tamagotchi: ένα αυγό που πεινούσε'),
    ),
    'erxomai!! 5 lepta 😂😂',
    'chat',
    '21:35',
    'Δεν έχουν ξεκινήσει ακόμα.',
    'Θυμούνται τον κόσμο πριν από το ίντερνετ.',
    'Η μέση τους.',
    'Παίξε μαζί τους ένα παλιό βιντεοπαιχνίδι. Κι άσ’ τους να κερδίσουν.',
    'Μπιπ μπιπ!',
  ),
  Cohort(
    'z',
    '📱',
    'Γενιά Ζ',
    '',
    1997,
    2012,
    'story',
    'Μετά το Χ και το Υ, το Ζ. Το ίντερνετ ήταν εδώ πριν από αυτούς.',
    (
      ('📱', 'Κινητό με οθόνη αφής'),
      ('▶️', 'YouTube αντί για τηλεόραση'),
      ('😂', 'Ένα emoji για κάθε περίσταση'),
    ),
    '😭😭😭',
    'emoji',
    '03:07',
    'Δεν κλαίνε. Γελάνε.',
    'Μαθαίνουν τα πάντα από ένα βίντεο, σε διπλή ταχύτητα.',
    'Ένα τηλέφωνο που χτυπάει.',
    'Στείλε κάτι αστείο. Τα τηλέφωνα δεν πιάνονται.',
    'Ποπ ποπ ποπ!',
  ),
  Cohort(
    'alpha',
    '🎮',
    'Γενιά Άλφα',
    '',
    2013,
    2024,
    'blocks',
    'Μετά το Z τελείωσαν τα λατινικά γράμματα. Κι έπιασαν τα δικά μας: Άλφα!',
    (
      ('🧱', 'Κόσμους που τους χτίζουν μόνοι τους'),
      ('🤳', 'Βιντεοκλήσεις με τη γιαγιά'),
      ('🤖', 'Ένα AI που απαντάει σε όλα'),
    ),
    '🦖🔥🍕🕺',
    'emoji',
    '14:05',
    'Το καταλαβαίνουν μόνο αυτοί.',
    'Φτιάχνουν το κινητό της γιαγιάς σε δέκα δευτερόλεπτα.',
    'Η μπαταρία στο 1%.',
    'Κάτσε να σου δείξουν το παιχνίδι τους. Μέχρι το τέλος.',
    'Τακ τακ τακ!',
  ),
  Cohort(
    'beta',
    '🤖',
    'Γενιά Βήτα',
    '',
    2025,
    2039,
    'moon',
    'Μετά το Άλφα, το Βήτα. Είναι τα μωρά της παρέας.',
    (
      ('🤖', 'Ρομπότ που σκουπίζουν'),
      ('🚗', 'Αυτοκίνητα που πάνε μόνα τους'),
      ('❓', 'Πράγματα που δεν έχουν βγει ακόμα'),
    ),
    'Γκα μπα μπα',
    'voice',
    '05:03',
    'Μάλλον θα πει «σ’ αγαπώ».',
    'Με ένα χαμόγελο παίρνουν ό,τι θέλουν.',
    'Μια πιπίλα που έπεσε κάτω.',
    'Κούκου… τσα!',
    'Γκα μπα μπα!',
  ),
)
BY_KEY = {cohort.key: cohort for cohort in ALL}


def of(birthday):
  """The one that somebody born that day is in. None without a birthday, and for the years
  before the first of them and after the last."""
  if not birthday:
    return None
  return next((one for one in ALL if one.first <= birthday.year <= one.last), None)


def members(people):
  """[(cohort, [who of these people is in it, the oldest first])], all of the cohorts."""
  born = sorted((one for one in people if one.birthday), key=lambda one: one.birthday)
  return [(cohort, [one for one in born if of(one.birthday) == cohort]) for cohort in ALL]


def ages(cohort, today):
  """(how old the youngest of them get this year, and the oldest). The youngest of those
  who are still being born are 0."""
  return max(today.year - cohort.last, 0), today.year - cohort.first


def is_being_born(cohort, today):
  return today.year <= cohort.last


def grew(cohort, today):
  """Over what they had: whether they have grown up with it already."""
  if is_being_born(cohort, today):
    return 'Θα μεγαλώσουν με'
  still = ages(cohort, today)[1] < family_clock.GROWN
  return 'Μεγαλώνουν με' if still else 'Μεγάλωσαν με'
