"""Space, for the family (family.py): /family/space/, with the words and the numbers of all
that is on it.

First how small we are: out of the door of our house and as far as anybody has ever seen, and
home again (site/far.ts). How long it takes to get to each place is at the pace of Starship
in orbit, PACE, all the way: nobody flies like that, and it is the easiest way to feel how
far everything is.

Then a flight of Starship as a film (site/flight.ts), the sixteenth, of 21 and 22 December
2026: the first time that both parts of a rocket came back from orbit, and were caught in the
air by their tower. The times are those SpaceX gave and what those who watched it wrote
(Spaceflight Now, New Atlas, Wikipedia's page of the flight), in seconds since it left.

Both are films in steps (site/film.ts): a Step has its words, how many seconds of the film it
is, and what its own clock shows meanwhile.

And the rockets before it, one step after the other, from the first human in space to those
who will walk on Mars: each at its real size, with the generation that took it
(family_cohorts.py) and how old each of us was that day.

From 21 December until Santa comes, which in Greece is when the year changes, he is on his way
in a Starship, at the same PACE: that is the top of the family page, with the rockets all
around it (macro/family_space.html, site/santa.ts, site/rockets.ts).

No App Engine imports here; tests in tests/family_space_test.py.
"""

from collections import namedtuple
from datetime import date
from datetime import timedelta

import family_clock
import family_cohorts
import panta_rhei

PACE = 27000  # km/h
MOON = 384400  # km from here

LEFT = (12, 21)  # month, day: when the one of the film left
HERE = (1, 1)  # and when he comes


# at: when he is here, and moon: when he goes by it, both naive UTC. km: how far he still is.
Sleigh = namedtuple('Sleigh', 'at moon left km')


def santa(now):
  """Where Santa is at that moment, a naive UTC one: from the day Starship left until he
  comes, and all of that day. None for the rest of the year."""
  today = panta_rhei.to_local(now).date()
  if (today.month, today.day) >= LEFT:
    day = date(today.year + 1, *HERE)
  elif (today.month, today.day) == HERE:
    day = today
  else:
    return None
  at = panta_rhei.midnight(day)
  left = max(at - now, timedelta())
  km = int(left / timedelta(hours=1) * PACE)
  return Sleigh(at, at - timedelta(minutes=round(MOON / PACE * 60)), left, km)


# starts, ends: of its own clock, in seconds since the rocket left. shows: which moment of it
# is written next to its name. word: what is written big while it plays. takes: how long
# Starship would need to get there.
Step = namedtuple(
  'Step',
  'key lasts title text fact starts ends shows word takes',
  defaults=('', 0, 0, None, '', ''),
)

FAR = (
  Step(
    'home',
    5,
    'Το σπίτι μας',
    'Εδώ είμαστε όλοι. Από εδώ ξεκινάμε.',
  ),
  Step(
    'city',
    7,
    'Η πόλη',
    'Χιλιάδες φώτα, και κάτω από το καθένα κάποιος. Το δικό μας δεν ξεχωρίζει πια.',
    takes='1 δευτερόλεπτο',
  ),
  Step(
    'greece',
    7,
    'Η Ελλάδα',
    'Δέκα εκατομμύρια άνθρωποι. Με το αυτοκίνητο θέλεις μια ολόκληρη μέρα για να τη διασχίσεις.',
    takes='2 λεπτά',
  ),
  Step(
    'earth',
    7,
    'Η Γη',
    'Οκτώ δισεκατομμύρια άνθρωποι πάνω σε μια μπάλα. Όλα όσα ξέρεις έγιναν εδώ.',
    takes='1,5 ώρα ο γύρος',
  ),
  Step(
    'moon',
    8,
    'Το φεγγάρι',
    'Τόσο μακριά είναι στ’ αλήθεια. Η Γη κι αυτό είναι δύο κουκκίδες, κι ανάμεσά τους τίποτα.',
    'Κανείς δεν έχει πάει πιο μακριά. Οι τελευταίοι ήταν τέσσερις αστροναύτες, τον Απρίλιο του 2026.',
    takes='14 ώρες',
  ),
  Step(
    'sun',
    8,
    'Ο Ήλιος',
    'Μέσα του χωράνε ένα εκατομμύριο Γες. Κι όμως, από εδώ είναι κι αυτός μια κουκκίδα.',
    'Το φως του κάνει οκτώ λεπτά να έρθει ως εμάς.',
    takes='7,5 μήνες',
  ),
  Step(
    'planets',
    8,
    'Όλοι οι πλανήτες',
    'Ο τελευταίος είναι ο Ποσειδώνας. Αν έφευγες μωρό, θα έφτανες ενήλικας.',
    'Το πιο μακρινό πράγμα που φτιάξαμε ποτέ, το Voyager 1, ταξιδεύει από το 1977.',
    takes='18 χρόνια',
  ),
  Step(
    'stars',
    8,
    'Το πιο κοντινό άστρο',
    'Κάθε άστρο που βλέπεις είναι ένας ήλιος. Το πιο κοντινό το λένε Εγγύτατο Κενταύρου.',
    'Αν είχαν ξεκινήσει οι Νεάντερταλ με Starship, τώρα θα έφταναν.',
    takes='170.000 χρόνια',
  ),
  Step(
    'galaxy',
    8,
    'Ο γαλαξίας μας',
    'Εκατοντάδες δισεκατομμύρια ήλιοι. Ο δικός μας είναι μια κουκκίδα ανάμεσά τους.',
    'Όσα άστρα βλέπεις τη νύχτα με τα μάτια σου είναι όλα εδώ μέσα, κοντά μας.',
    takes='4 δισ. χρόνια',
  ),
  Step(
    'neighbour',
    8,
    'Η γειτόνισσα',
    'Η Ανδρομέδα, ο πιο κοντινός μεγάλος γαλαξίας. Τις πολύ σκοτεινές νύχτες φαίνεται και χωρίς τηλεσκόπιο.',
    'Το φως της που βλέπουμε έφυγε πριν από δυόμισι εκατομμύρια χρόνια.',
    takes='100 δισ. χρόνια',
  ),
  Step(
    'everything',
    9,
    'Όσα φαίνονται',
    'Κάθε κουκκίδα εδώ είναι ένας ολόκληρος γαλαξίας. Είναι δισεκατομμύρια, κι εμείς κάπου ανάμεσα.',
    'Πιο πέρα έχει κι άλλα, αλλά το φως τους δεν πρόλαβε ακόμα να έρθει.',
    takes='ποτέ',
  ),
  Step(
    'back',
    11,
    'Κι όμως',
    'Μέσα σε όλα αυτά, πάνω σε μια κουκκίδα, υπάρχει ένα σπίτι που μας χωράει όλους.',
  ),
)
# What is written in the picture.
NAMES = {
  'us': 'εμείς',
  'moon': 'Φεγγάρι',
  'sun': 'Ήλιος',
  'mercury': 'Ερμής',
  'venus': 'Αφροδίτη',
  'mars': 'Άρης',
  'jupiter': 'Δίας',
  'saturn': 'Κρόνος',
  'uranus': 'Ουρανός',
  'neptune': 'Ποσειδώνας',
  'proxima': 'Εγγύτατος Κενταύρου',
  'sirius': 'Σείριος',
  'andromeda': 'Ανδρομέδα',
  'years': 'έτη φωτός',
}


# metres: how tall it stood. back: whether it can come back and leave again, all of it or
# some. day: when that step was made, there. born: when whoever led it was, in it or from here.
Rocket = namedtuple('Rocket', 'key name day metres back born text')

ROCKETS = (
  Rocket(
    'vostok',
    'Vostok',
    date(1961, 4, 12),
    38.4,
    False,
    date(1934, 3, 9),
    'Ο Γιούρι Γκαγκάριν, ο πρώτος άνθρωπος στο διάστημα. Φεύγοντας είπε «Поехали!»: πάμε!',
  ),
  Rocket(
    'saturn-v',
    'Saturn V',
    date(1969, 7, 20),
    110.6,
    False,
    date(1930, 8, 5),
    'Ο Νιλ Άρμστρονγκ πατάει πρώτος στο φεγγάρι.',
  ),
  Rocket(
    'shuttle',
    'Space Shuttle',
    date(1981, 4, 12),
    56.1,
    True,
    date(1930, 9, 24),
    'Το διαστημικό λεωφορείο: φεύγει πύραυλος και γυρίζει αεροπλάνο. Ίδια μέρα με τον Γκαγκάριν, είκοσι χρόνια μετά.',
  ),
  Rocket(
    'soyuz',
    'Soyuz',
    date(2000, 11, 2),
    51.1,
    False,
    date(1949, 7, 26),
    'Οι πρώτοι τρεις μπαίνουν στον Διεθνή Διαστημικό Σταθμό. Από τότε πάντα κάποιος μένει στο διάστημα.',
  ),
  Rocket(
    'falcon-9',
    'Falcon 9',
    date(2015, 12, 21),
    70,
    True,
    date(1971, 6, 28),
    'Ένας πύραυλος της SpaceX γυρίζει από το διάστημα και προσγειώνεται όρθιος.',
  ),
  Rocket(
    'sls',
    'SLS',
    date(2026, 4, 1),
    98.3,
    False,
    date(1975, 11, 11),
    'Πάμε πάλι στο φεγγάρι! Τέσσερις άνθρωποι έκαναν τον γύρο του. Μετά θα ξαναπατήσουμε.',
  ),
  Rocket(
    'starship',
    'Starship',
    date(2026, 12, 21),
    124.4,
    True,
    date(1971, 6, 28),
    'Φεύγει και γυρίζει ολόκληρο. Το φτιάχνει η SpaceX του Έλον Μασκ, για να πάμε στο φεγγάρι και στον Άρη.',
  ),
)
BY_KEY = {rocket.key: rocket for rocket in ROCKETS}


def ages(rocket, people):
  """[(who of us was here already, how old that day)], the oldest first."""
  born = [one for one in people if one.birthday and one.birthday <= rocket.day]
  born.sort(key=lambda one: one.birthday)
  return [(one, family_clock.age_on(one.birthday, rocket.day)) for one in born]


def next_cohort(today):
  """The generation of whoever is ten years old now: they have the time to get there."""
  return family_cohorts.of(date(today.year - 10, 1, 1))


def next_ones(people, today):
  """Those of us who are still growing up: one of them may be the first on Mars."""
  small = [
    one
    for one in people
    if one.birthday and family_clock.age_on(one.birthday, today) < family_clock.GROWN
  ]
  return sorted(small, key=lambda one: one.birthday)


def clock(seconds):
  """'T+6:29', as they count at a launch."""
  minutes, rest = divmod(abs(seconds), 60)
  hours, minutes = divmod(minutes, 60)
  text = '%d:%02d:%02d' % (hours, minutes, rest) if hours else '%d:%02d' % (minutes, rest)
  return 'T%s%s' % ('−' if seconds < 0 else '+', text)


FLIGHT = (
  Step(
    'ready',
    7,
    'Έτοιμο;',
    'Το Starship είναι ο πιο ψηλός πύραυλος που πέταξε ποτέ: 124 μέτρα, πιο ψηλός κι από τρεις Λευκούς Πύργους, τον έναν πάνω στον άλλον.',
    'Μέσα του έχει 5.400 τόνους καύσιμα, όσο ζυγίζουν χίλιοι ελέφαντες.',
    starts=-7,
    ends=0,
    shows=-7,
  ),
  Step(
    'liftoff',
    14,
    'Απογείωση!',
    'Ανάβουν και οι 33 μηχανές μαζί. Σπρώχνουν όσο εβδομήντα τζάμπο.',
    'Καίνε φυσικό αέριο, όπως μια κουζίνα, με παγωμένο οξυγόνο.',
    starts=0,
    ends=138,
    shows=0,
  ),
  Step(
    'apart',
    9,
    'Χωρίζουν στα δύο',
    'Το πάνω μέρος ανάβει τις μηχανές του ενώ είναι ακόμα κολλημένο. Το κάτω μέρος κάνει τούμπα και γυρίζει πίσω.',
    'Τρέχουν ήδη με 5.700 χιλιόμετρα την ώρα: Αθήνα–Θεσσαλονίκη σε τρία λεπτά.',
    starts=138,
    ends=182,
    shows=140,
    word='Φσσσς!',
  ),
  Step(
    'chopsticks',
    11,
    'Τα ξυλάκια',
    'Το κάτω μέρος γυρίζει στην εξέδρα. Πόδια δεν έχει: το πιάνει στον αέρα ο πύργος με δύο μπράτσα, όπως πιάνεις το σούσι με τα ξυλάκια.',
    'Μία από τις 13 μηχανές δεν άναψε. Δεν πείραξε: οι άλλες 12 έφτασαν.',
    starts=352,
    ends=389,
    shows=389,
    word='Κλακ!',
  ),
  Step(
    'orbit',
    7,
    'Γύρω από τη Γη',
    'Το πάνω μέρος είναι στα 275 χιλιόμετρα. Έναν γύρο της Γης τον κάνει σε μιάμιση ώρα.',
    'Πετάει με 28.000 χιλιόμετρα την ώρα και δεν καίει τίποτα: πέφτει γύρω γύρω και ποτέ δεν φτάνει κάτω.',
    starts=1576,
    ends=2040,
    shows=1576,
  ),
  Step(
    'parcels',
    8,
    'Το δρομολόγιο',
    'Βγαίνουν 24 δορυφόροι, ένας ένας, σαν καραμέλες από το κουτί τους. Στέλνουν ίντερνετ στη Γη.',
    'Η πόρτα του είναι μια σχισμή, σαν του γραμματοκιβωτίου.',
    starts=2087,
    ends=4510,
    shows=2087,
  ),
  Step(
    'rounds',
    8,
    'Δεκατέσσερις γύροι',
    'Είκοσι δύο ώρες εκεί πάνω. Σε κάθε γύρο, μία ανατολή και ένα ηλιοβασίλεμα.',
    'Όλοι μαζί κάνουν 585.000 χιλιόμετρα: μέχρι το φεγγάρι και τον μισό δρόμο πίσω.',
    starts=4510,
    ends=77727,
    shows=77727,
  ),
  Step(
    'fire',
    8,
    'Φωτιά',
    'Μπαίνει στην ατμόσφαιρα με 26.000 χιλιόμετρα την ώρα και ο αέρας γύρω του καίει. Το προστατεύουν 19.000 πλακάκια.',
    'Έξω έχει 1.400 βαθμούς, πιο πολύ κι από τη λάβα.',
    starts=79512,
    ends=80940,
    shows=79512,
  ),
  Step(
    'flip',
    8,
    'Η τούμπα',
    'Πέφτει μπρούμυτα, σαν βουτιά με την κοιλιά. Λίγο πριν από το έδαφος γυρίζει όρθιο.',
    'Στη Γη ακούγονται δύο μπαμ: ερχόταν πιο γρήγορα κι από τον ήχο του.',
    starts=80947,
    ends=81119,
    shows=81111,
    word='Μπαμ μπαμ!',
  ),
  Step(
    'caught',
    15,
    'Το έπιασε κι αυτό!',
    'Πρώτη φορά στην ιστορία γύρισαν και τα δύο κομμάτια. Τώρα θέλει μόνο καύσιμα, και ξαναφεύγει.',
    'Μετά θα μάθει να γεμίζει καύσιμα στο διάστημα. Έτσι θα φτάσει στο φεγγάρι και στον Άρη.',
    starts=81119,
    ends=81129,
    shows=81129,
    word='Κλακ!',
  ),
)
