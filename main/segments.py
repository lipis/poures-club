"""What the random segments of Poures TV are drawn from (control/tv_segments.py): a day of long
ago and what the ranking was like on it, four answers of which only one is right, the numbers
that nobody has asked for, and everything that is only there for the joke.

Whatever is drawn takes its dice with it, so the same ones give the same thing: the shows are the
same all day (tv_shows.dice_of()), and what comes between them is another one every time.

Nobody is laughed at for having lost: where only one of the two has a name, it is the one who won.

Plain module: no App Engine imports. A match here is a row of match_cache.rows(), and somebody is
whatever their key is. Tests in tests/segments_test.py."""

from collections import Counter
from collections import namedtuple
from datetime import date
from datetime import timedelta
import re

import seasons

ANSWERS = 4
FEW = 20  # up to here the wrong numbers are next to the right one, and from here on in proportion
SHARES = (0.55, 0.7, 0.85, 1.2, 1.45, 1.8)
MINUTES = 40  # of a set, when somebody has to say something
BALLS, BALL = 3, 0.067  # in a match, and how many metres one is
BURNT, POTATO = 320, 120  # calories, of each of the two in a set, and in one that is boiled
UNLUCKY = 13
# What a question is worth, in potatoes. It goes up as fast as in the real one.
PRIZES = (100, 500, 1000, 2000, 5000, 10_000, 32_000, 64_000, 125_000, 500_000, 1_000_000)
SAID = re.compile(r'\{[^}]*\}')  # in between the moves, when somebody had something to say

# sets: of all the matches. won: how many matches somebody has won, and without a set for the other
# (sweeps) or on the thirteenth of a month (unlucky). weekdays: how many on each, Monday is 0.
Counts = namedtuple('Counts', 'matches sets won sweeps unlucky weekdays')


###############################################################################
# The matches
###############################################################################
def standing(history, day, active_days):
  """[(who, their Elo)] at the end of a day, the best first, without whoever hadn't played for so
  long by then. history: {who: [(a day in ISO, their Elo at the end of it)]}, the oldest first."""
  since, until = (day - timedelta(active_days)).isoformat(), day.isoformat()
  found = []
  for who, days in history.items():
    before = [(when, elo) for when, elo in days if when <= until]
    if before and before[-1][0] > since:
      found.append((who, before[-1][1]))
  return sorted(found, key=lambda row: -row[1])


def days_of(rows):
  """{a day: the numbers of its rows}."""
  found = {}
  for number, row in enumerate(rows):
    found.setdefault(row[0], []).append(number)
  return found


def counts(rows):
  won = [row for row in rows if row[3] != row[4]]
  return Counts(
    matches=len(rows),
    sets=sum(row[3] + row[4] for row in rows),
    won=len(won),
    sweeps=sum(min(row[3], row[4]) == 0 for row in won),
    unlucky=sum(row[0].day == UNLUCKY for row in won),
    weekdays=Counter(row[0].weekday() for row in rows),
  )


def met(rows):
  """{two of them: how many times they have played}."""
  return Counter(frozenset((row[1], row[2])) for row in rows if row[1] != row[2])


def played(rows):
  """{somebody: (how many matches they have played, the day of the first one)}. rows: the oldest
  first."""
  times, first = Counter(who for row in rows for who in row[1:3]), {}
  for row in rows:
    for who in row[1:3]:
      first.setdefault(who, row[0])
  return {who: (n, first[who]) for who, n in times.items()}


def only_first(found):
  """The one of a Counter that has more than any other, or None when there are two of them."""
  best = found.most_common(2)
  if not best or (len(best) == 2 and best[0][1] == best[1][1]):
    return None
  return best[0][0]


###############################################################################
# The games of chess
###############################################################################
def moves_in(text):
  """The moves in the text of a game, of both of them."""
  return [word for word in SAID.sub(' ', text or '').split() if word[0].isalpha()]


def is_mate(game):
  """Whether a game of chess_club.finished() went on to the end. One that didn't begin from the
  first square of all isn't for a board that has to find out where everything stands."""
  return '#' in (game.get('_moves') or '') and not game.get('FEN')


###############################################################################
# The questions
###############################################################################
def close_to(right, dice):
  """Three numbers that it could be as well."""
  if right < FEW:
    around = [right + n for n in range(-5, 8) if n and right + n > 0]
    return dice.sample(around, ANSWERS - 1)
  return [round(right * share) for share in dice.sample(SHARES, ANSWERS - 1)]


def among_numbers(right, dice):
  """([four of them, the smallest first], which one is right)."""
  found = sorted([right, *close_to(right, dice)])
  return found, found.index(right)


def among(right, others, dice, order=None):
  """The same with anything else. order: what puts them in a row, and by chance without one. None
  when there aren't enough of the others."""
  others = [one for one in dict.fromkeys(others) if one != right]
  if len(others) < ANSWERS - 1:
    return None
  found = [right, *dice.sample(others, ANSWERS - 1)]
  if order:
    found.sort(key=order)
  else:
    dice.shuffle(found)
  return found, found.index(right)


def scores(sets):
  """Every way that a match of so many sets can end, for whoever is first in it."""
  best = max(sets)
  return [(best, n) for n in range(best)] + [(n, best) for n in range(best)]


# Questions that nobody has to know anything for. right: which of the four. more: what is said
# once it is out.
Riddle = namedtuple('Riddle', 'text answers right more')

RIDDLES = (
  Riddle(
    'Τι μπαίνει πρώτο στον πουρέ;',
    ('Η πατάτα', 'Μια άλλη πατάτα', 'Κι άλλη πατάτα', 'Όλα τα παραπάνω'),
    3,
    'Το γάλα ήρθε αργότερα.',
  ),
  Riddle(
    'Πόσο κρατάει ένα «τελευταίο σετ και φεύγουμε»;',
    ('Ένα σετ', 'Δύο σετ', 'Τρία σετ', 'Ώσπου να σβήσουν τα φώτα'),
    3,
    'Και μετά άλλο ένα, στα τυφλά.',
  ),
  Riddle(
    'Η μπάλα ακούμπησε τη γραμμή. Ήταν μέσα;',
    ('Ναι', 'Όχι', 'Εξαρτάται ποιος κερδίζει', 'Ξαναπαίζεται'),
    2,
    'Έτσι ήταν πάντα.',
  ),
  Riddle(
    'Τι φταίει όταν χάνεις;',
    ('Ο αέρας', 'Η ρακέτα', 'Το γήπεδο', 'Όλα εκτός από εσένα'),
    3,
    'Το λέει και ο προπονητής σου. Δηλαδή εσύ.',
  ),
  Riddle(
    'Ραντεβού στις εφτά. Πότε έρχονται όλοι;',
    ('Στις εφτά', 'Στις εφτά και τέταρτο', '«Σε πέντε λεπτά είμαι εκεί»', 'Στις οχτώ'),
    2,
    'Το είπε από το μπάνιο.',
  ),
  Riddle(
    'Τι πάει πάντα στραβά στο σκάκι;',
    ('Ο αξιωματικός', 'Το σχέδιο', 'Το άλογο', 'Ο πύργος'),
    1,
    'Από την τρίτη κίνηση και μετά.',
  ),
  Riddle(
    'Πόσες πατάτες χωράει μία θήκη για ρακέτες;',
    ('Έξι', 'Δεκαπέντε', 'Το δοκιμάσαμε, μη ρωτάς', 'Τριάντα οχτώ'),
    2,
    'Η ρακέτα έμεινε έξω.',
  ),
  Riddle(
    '«Σήμερα θα παίξω χαλαρά». Τι σημαίνει;',
    ('Θα παίξει χαλαρά', 'Θα σου ρίξει 6–0', 'Πονάει κάπου', 'Έφαγε πολύ'),
    1,
    'Και μετά θα ζητήσει συγγνώμη.',
  ),
  Riddle(
    'Τι είναι πιο γρήγορο από το φως;',
    ('Ο ήχος', 'Η σκέψη', 'Τίποτα', 'Όποιος φωνάζει «άουτ»'),
    3,
    'Η μπάλα δεν έχει πέσει ακόμα.',
  ),
  Riddle(
    'Χάνεις 5–0. Τι σκέφτεσαι;',
    ('Πάμε πόντο πόντο', 'Να αλλάξω ρακέτα', 'Τι θα φάμε', 'Όλα πάνε όπως τα σχεδίασα'),
    3,
    'Τώρα έρχεται το δύσκολο κομμάτι του σχεδίου.',
  ),
)

# About the four that everybody knows and the four of our own (seasons.SLAM_NAMES). None of it can
# change next year.
SLAM_RIDDLES = (
  Riddle(
    'Σε ποιο δικό μας Slam γεμίζουν τα παπούτσια χώμα;',
    ('Pouralian Open', 'Poures Garros', 'Wimblemash', 'Us Open'),
    1,
    'Και μετά το αυτοκίνητο.',
  ),
  Riddle(
    'Πόσα Roland Garros έχει πάρει ο Rafa Nadal;',
    ('9', '11', '14', 'Όσα ήθελε'),
    2,
    'Και το «όσα ήθελε» δεν ήταν πολύ λάθος.',
  ),
  Riddle(
    'Πόσες ώρες κράτησε ο πιο μεγάλος αγώνας στο Wimbledon;',
    ('5', '8', '11', 'Παίζεται ακόμα'),
    2,
    '11 ώρες και 5 λεπτά, σε τρεις μέρες. Το 2010.',
  ),
  Riddle(
    'Τι τρώνε όλοι στο Wimbledon;',
    ('Πουρέ', 'Φράουλες με κρέμα', 'Σουβλάκια', 'Τα νύχια τους'),
    1,
    'Για τον πουρέ το συζητάμε ακόμα.',
  ),
  Riddle(
    'Σε ποια πόλη παίζεται το Australian Open;',
    ('Σίδνεϊ', 'Βιέννη', 'Καμπέρα', 'Μελβούρνη'),
    3,
    'Στη Βιέννη δεν έχει καγκουρό.',
  ),
  Riddle(
    'Ποιο από τα τέσσερα Slam παίχτηκε πρώτο;',
    ('Australian Open', 'Roland Garros', 'Wimbledon', 'US Open'),
    2,
    'Το 1877. Χωρίς τάι μπρέικ.',
  ),
  Riddle(
    'Τι χρώμα πρέπει να φοράς για να παίξεις στο Wimbledon;',
    ('Άσπρο', 'Πράσινο', 'Τιρκουάζ', 'Ό,τι είναι καθαρό'),
    0,
    'Ακόμα και στις κάλτσες.',
  ),
  Riddle(
    'Τι παίρνει όποιος κερδίσει και τα τέσσερα δικά μας Slam σε μία χρονιά;',
    ('Ένα κύπελλο', 'Τέσσερα κύπελλα', 'Μία αγκαλιά', 'Δεν ξέρουμε, δεν μας έχει τύχει'),
    3,
    'Θα το σκεφτούμε όταν έρθει η ώρα.',
  ),
)

###############################################################################
# The cups that are on their way
###############################################################################
# What a potato writes home from the city of each Slam, by the season of ours.
Trip = namedtuple('Trip', 'city lines')
TRIPS = {
  'winter': Trip(
    'Μελβούρνη',
    (
      'Εδώ έχει 40 βαθμούς. Ξεφλουδίζω.',
      'Είδα ένα καγκουρό. Έχει καλύτερο σερβίς από εμένα.',
      'Έχουν καλοκαίρι τον Γενάρη. Κι εγώ πήρα παλτό.',
    ),
  ),
  'spring': Trip(
    'Παρίσι',
    (
      'Χώμα παντού. Επιτέλους νιώθω σαν στο σπίτι μου.',
      'Εδώ με λένε pomme de terre. Κοκκίνισα.',
      'Παρήγγειλα πατάτες. Ήταν συγγενείς.',
    ),
  ),
  'summer': Trip(
    'Λονδίνο',
    (
      'Βρέχει από το πρωί. Έβγαλα φύτρα.',
      'Φοράνε όλοι άσπρα. Εγώ ήρθα με τη φλούδα.',
      'Fish and chips. Δεν θέλω να το συζητήσω.',
    ),
  ),
  'autumn': Trip(
    'Μεγάλο Μήλο',
    (
      'Είμαι η πιο μεγάλη πατάτα στο Μεγάλο Μήλο.',
      'Δεν κοιμάται κανείς. Ούτε οι δικοί μου στο σακί.',
      'Εδώ με κάνουν τηγανητή και με λένε γαλλική. Είμαι από τη Νάξο.',
    ),
  ),
}
# What is said under the clock of the draw.
WAITING = (
  'Μέχρι τότε όλοι είναι αήττητοι.',
  'Όποιος λέει ότι δεν έχει άγχος, έχει άγχος.',
  'Λίγοι παίζουν. Όλοι οι άλλοι ξέρουν καλύτερα.',
  'Η κληρωτίδα κάνει ζέσταμα.',
)
# And once the potato that knows the future has said who will win.
FORESEEN = (
  'Κάθε φορά λέει κι άλλο όνομα. Κάποτε θα πέσει μέσα.',
  'Δεν ξέρει από τένις. Ξέρει από μέλλον.',
  'Έχει στοιχεία. Δεν τα δείχνει σε κανέναν.',
  'Το είδε στον πάτο της κατσαρόλας.',
)
# On the board of the airport: why the cup of each season hasn't left yet, and what they say to
# everybody.
DELAYS = {
  'winter': 'Ψάχνει αντηλιακό',
  'spring': 'Μαζεύει χώμα',
  'summer': 'Περιμένει να βρέξει',
  'autumn': 'Ζητάει ησυχία',
}
CALLS = (
  'Μην αφήνετε τις ρακέτες σας χωρίς επίβλεψη.',
  'Ο πουρές ταξιδεύει μόνο σε συσκευασία των 100 ml.',
  'Όσοι έκαναν διπλό λάθος, να περάσουν ξανά από τον έλεγχο.',
  'Ο τελευταίος που μπαίνει στο αεροπλάνο φέρνει τις μπάλες.',
)


BOARD = 6  # lines on it
# When a draw is not.
NEVER = (
  'Χτες',
  'Όταν στεγνώσει το γήπεδο',
  'Όποτε μπορούν όλοι',
  'Μετά το φαγητό',
  'Αν είχα προσέξει, θα το ήξερα',
)


def cups_ahead(today, known=()):
  """[(the name of a Slam, its season)] of the next four seasons, the one of today first, without
  the ones that are on the site already."""
  found = []
  for n in range(4):
    month = today.month - 1 + 3 * n
    day = date(today.year + month // 12, month % 12 + 1, 1)
    found.append((seasons.slam_name(day), seasons.season(day)))
  return [(name, season) for name, season in found if name not in known]


###############################################################################
# Only for the joke
###############################################################################
# What Excuses Ltd has in stock.
EXCUSES = (
  'Ο ήλιος ήταν στα μάτια μου. Και στα δύο.',
  'Είχα τη λάθος ρακέτα. Τη δική μου.',
  'Με κοίταζε μια γάτα.',
  'Φυσούσε μόνο από τη δική μου μεριά.',
  'Έφαγα μουσακά στις τέσσερις.',
  'Το Elo μου δεν είχε φορτώσει ακόμα.',
  'Οι μπάλες ήταν πολύ στρογγυλές.',
  'Δεν ήξερα ότι μετράει.',
  'Το γήπεδο έγερνε.',
  'Το έχασα επίτηδες, για το σασπένς.',
  'Σκεφτόμουν την επόμενη παρτίδα σκάκι.',
  'Τα παπούτσια είναι καινούργια. Από το 2019.',
  'Κοιμήθηκα οχτώ ώρες. Δεν το έχω συνηθίσει.',
  'Το ζέσταμα πάντως το κέρδισα.',
  'Χτύπησε ένα τηλέφωνο. Στο διπλανό γήπεδο.',
  'Ήταν μέσα. Όλα ήταν μέσα.',
  'Ο υπολογιστής λέει ότι κέρδιζα. Ώσπου έχασα.',
  'Ο ρυθμός ήταν σωστός. Τα χιλιόμετρα ήταν πολλά.',
  'Έβλεπα τηλεόραση. Αυτήν εδώ.',
)

# The stars of the potato. first: the month and the day that it begins, as the real one does. sky:
# what the lines from star to star look like, in a square of 100.
Sign = namedtuple('Sign', 'name first sky')

SIGNS = (
  Sign(
    'Τηγανητή',
    (3, 21),
    (
      ((25, 50), (32, 90), (68, 90), (75, 50), (25, 50)),
      ((34, 50), (30, 15), (43, 13), (45, 50)),
      ((53, 50), (55, 8), (67, 10), (65, 50)),
    ),
  ),
  Sign(
    'Φούρνου',
    (4, 20),
    (
      ((14, 62), (28, 44), (55, 38), (80, 47), (87, 65), (68, 82), (38, 83), (14, 62)),
      ((36, 62), (52, 57), (67, 63)),
      ((48, 28), (53, 19), (47, 9)),
    ),
  ),
  Sign(
    'Baby',
    (5, 21),
    (
      ((10, 48), (23, 33), (40, 40), (42, 57), (27, 67), (10, 48)),
      ((56, 60), (69, 45), (85, 52), (89, 69), (72, 79), (56, 60)),
    ),
  ),
  Sign(
    'Κροκέτα',
    (6, 21),
    (
      ((17, 66), (23, 50), (69, 27), (83, 34), (81, 50), (34, 75), (17, 66)),
      ((69, 27), (66, 42), (81, 50)),
    ),
  ),
  Sign(
    'Πουρές',
    (7, 23),
    (
      ((9, 80), (22, 59), (36, 50), (42, 33), (56, 26), (66, 44), (80, 57), (91, 80), (9, 80)),
      ((36, 50), (51, 57), (66, 44)),
    ),
  ),
  Sign(
    'Βραστή',
    (8, 23),
    (
      ((6, 48), (17, 52), (21, 87), (79, 87), (83, 52), (94, 48)),
      ((17, 52), (50, 46), (83, 52)),
      ((39, 35), (44, 24), (38, 12)),
      ((60, 35), (65, 23), (59, 10)),
    ),
  ),
  Sign(
    'Πατατοσαλάτα',
    (9, 23),
    (
      ((9, 50), (24, 78), (50, 88), (76, 78), (91, 50), (9, 50)),
      ((27, 50), (36, 27), (48, 50)),
      ((52, 50), (66, 20), (77, 50)),
    ),
  ),
  Sign(
    'Καυτερή',
    (10, 23),
    (((15, 11), (23, 23), (36, 28), (59, 36), (77, 55), (86, 84), (62, 74), (42, 57), (23, 23)),),
  ),
  Sign(
    'Τσιπς',
    (11, 22),
    (
      ((12, 50), (33, 27), (62, 22), (88, 37), (66, 46), (38, 53), (12, 50)),
      ((28, 77), (51, 60), (82, 61), (61, 79), (28, 77)),
    ),
  ),
  Sign(
    'Γεμιστή',
    (12, 22),
    (
      ((12, 54), (27, 82), (65, 86), (88, 55), (12, 54)),
      ((24, 54), (33, 35), (46, 44), (57, 28), (70, 41), (78, 55)),
    ),
  ),
  Sign(
    'Νιόκι',
    (1, 20),
    (
      ((12, 33), (27, 21), (40, 32), (27, 45), (12, 33)),
      ((57, 29), (71, 17), (86, 28), (72, 42), (57, 29)),
      ((33, 71), (50, 57), (67, 71), (50, 86), (33, 71)),
    ),
  ),
  Sign(
    'Γλυκοπατάτα',
    (2, 19),
    (
      ((7, 74), (25, 51), (50, 37), (74, 30), (93, 14), (84, 44), (61, 64), (34, 77), (7, 74)),
      ((38, 60), (52, 55)),
    ),
  ),
)
STARS = (
  'Ο Ερμής είναι ανάδρομος και φταίει για το backhand.',
  'Κάτι μεγάλο έρχεται. Μάλλον το φαγητό.',
  'Σήμερα έχεις δίκιο. Μην το συνηθίσεις.',
  'Μια παλιά ήττα θα σε πάρει τηλέφωνο.',
  'Πρόσεξε το στόμα σου. Η πατάτα καίει.',
  'Τα άστρα λένε ναι. Το γόνατο λέει όχι.',
  'Θα βρεις κάτι που έψαχνες. Κάτω από τον καναπέ.',
  'Κάποιος σε σκέφτεται. Χρωστάς μπάλες.',
  'Καλή μέρα για σερβίς. Κακή για το δεύτερο.',
  'Μην πάρεις αποφάσεις πριν από το φαγητό. Ούτε μετά.',
  'Μια άγνωστη γάτα θα σου αλλάξει τη ζωή. Για δέκα λεπτά.',
  'Ο Άρης μπαίνει στο γήπεδο. Το είχε κλείσει από την Τρίτη.',
  'Η υπομονή σου θα ανταμειφθεί. Η πίτσα έρχεται σε 40 λεπτά.',
  'Σε βλέπω να ανεβαίνεις. Σκάλες, κυρίως.',
  'Ο Δίας σού χαμογελάει. Έχει κάτι στα δόντια.',
  'Ήρθε η ώρα να πεις την αλήθεια. Ήταν άουτ.',
  'Ξαφνική αλλαγή στα σχέδια: θα μείνεις στον καναπέ.',
  'Τα άστρα δεν ξέρουν τίποτα για σένα. Ρωτάνε από εδώ κι από εκεί.',
)
LUCKY = ('6–4', '7–5', '7–6', '6–0', '6–3', '10–8')

# On the board outside the changing rooms: (what, what else there is to know). is_lost: or found.
Notice = namedtuple('Notice', 'is_lost what line')
NOTICES = (
  Notice(True, 'Ένα πρώτο σερβίς', 'Το είδαν για τελευταία φορά στο 40–15.'),
  Notice(True, 'Ένα backhand', 'Σαν καινούργιο. Δεν το έχει χρησιμοποιήσει ποτέ κανείς.'),
  Notice(True, 'Μία κάλτσα', 'Η άλλη δεν τρώει και δεν κοιμάται.'),
  Notice(True, 'Μία μπάλα, κίτρινη', 'Απαντάει στο όνομα «μέσα ήταν».'),
  Notice(True, 'Η όρεξη για τρέξιμο', 'Χάθηκε κάπου στο έκτο χιλιόμετρο.'),
  Notice(True, 'Το τηλεκοντρόλ', 'Μη σηκωθείς. Κάθεσαι πάνω του.'),
  Notice(True, 'Ένα 5–1', 'Το είχαμε στα χέρια μας.'),
  Notice(True, 'Μία μαύρη βασίλισσα', 'Βγήκε στη δωδέκατη κίνηση και δεν ξαναγύρισε.'),
  Notice(False, 'Ένα άλογο', 'Πάει δύο μπροστά και ένα δίπλα. Μάλλον είναι από σκάκι.'),
  Notice(False, 'Μία πατάτα', 'Λέει ότι σας ξέρει όλους.'),
  Notice(False, 'Ένα μπουφάν', 'Στην τσέπη έχει δύο μπάλες και μία δικαιολογία.'),
  Notice(False, 'Τρεις μπάλες', 'Καμία δεν είναι αυτή που ψάχνετε.'),
  Notice(False, 'Ένα ποδήλατο, σε ανηφόρα', 'Δίπλα του κάθεται κάποιος και δεν θέλει να μιλήσει.'),
  Notice(False, 'Ένα χαμόγελο', 'Το άφησε κάποιος μετά το τάι μπρέικ.'),
)

# Why there is no picture.
REASONS = (
  'Κάποιος πάτησε το καλώδιο.',
  'Μια γάτα κάθισε στο κουμπί.',
  'Ψάχνουμε το τηλεκοντρόλ. Μήπως κάθεστε πάνω του;',
  'Ο σκηνοθέτης βγήκε για τσιγάρο το 2009.',
  'Η κεραία γύρισε να δει τον αγώνα.',
  'Το σήμα πέρασε, αλλά ήταν άουτ.',
  'Στο στούντιο έφτασαν οι πίτσες.',
  'Αλλάζουμε μια λάμπα. Είμαστε έξι και έχουμε εφτά γνώμες.',
  'Κάποιος έβγαλε την πρίζα για να φορτίσει το κινητό του.',
  'Δεν χάλασε τίποτα. Θέλαμε λίγη ησυχία.',
)

# What the pill is for (Lipis, 2026-12-31: "fukitol"). The first three are on every poster of it.
TROUBLES = (
  'Έχασες πάλι;',
  'Έφαγες κουλούρι;',
  'Πέφτει το Elo σου;',
  'Οδηγούσες 5–1;',
  'Διπλό λάθος στο match point;',
  'Το φιλέ δεν σε συμπαθεί;',
  'Ήταν μέσα και είπαν άουτ;',
  'Έβρεξε μόλις έφτασες;',
  'Πάει η βασίλισσα;',
  'Σε πέρασαν στην κατάταξη;',
  'Έγραψες στο group και κανείς;',
  'Έτρεξες χωρίς ρολόι;',
  'Όλα τα γήπεδα κλεισμένα;',
)
# And what it does about it, which is nothing.
RELIEF = (
  'Δεν λύνει τίποτα. Απλώς παύει να σε νοιάζει.',
  'Το σκορ μένει ίδιο. Εσύ όχι.',
  'Για όταν λες «δεν πειράζει» και θέλεις να το εννοείς.',
  'Κάθε μέρα, πριν από τη δικαιολογία.',
  'Έχει κι αύριο ματς.',
)

# On the last page of Poures Text.
SMALL_ADS = (
  'Πωλείται ρακέτα. Έχει κάνει μόνο forehand.',
  'Ζητείται τέταρτος για διπλό. Και τρίτος.',
  'Χαρίζεται γάτα. Δεν φεύγει.',
  'Αλλάζω δύο σετ με ένα σουβλάκι.',
  'Νοικιάζεται θέση στον πάγκο. Με θέα.',
  'Πωλείται διάδρομος γυμναστικής. Τώρα είναι κρεμάστρα.',
  'Μαθήματα σερβίς. Το έχω δει σε βίντεο.',
  'Ζητείται ησυχία στο match point.',
  'Αγοράζω δικαιολογίες, χονδρική.',
  'Πωλείται σκακιέρα. Λείπει ο βασιλιάς. Παραιτήθηκε.',
  'Χαρίζεται ποδήλατο. Μόνο για κατηφόρες.',
  'Βρέθηκε το νόημα της ζωής. Ήταν στο αυτοκίνητο.',
)


def sign_of(day):
  """Which of SIGNS somebody is who was born on that day."""
  when = (day.month, day.day)
  begun = [sign for sign in SIGNS if sign.first <= when]
  # The first days of January are still those of December.
  return SIGNS.index(max(begun or SIGNS, key=lambda sign: sign.first))


def last_day(number):
  """(the month, the day) on which a sign of SIGNS ends: the day before the next one."""
  month, day = SIGNS[(number + 1) % len(SIGNS)].first
  return month, day - 1


def all_the_jokes():
  """Everything in here that is said to somebody, so that no language misses one of them."""
  for one in (*RIDDLES, *SLAM_RIDDLES):
    yield from (one.text, *one.answers, one.more)
  for trip in TRIPS.values():
    yield from (trip.city, *trip.lines)
  yield from (*WAITING, *FORESEEN, *DELAYS.values(), *CALLS, *NEVER)
  yield from (*EXCUSES, *STARS, *REASONS, *TROUBLES, *RELIEF, *SMALL_ADS)
  yield from (sign.name for sign in SIGNS)
  yield from (part for one in NOTICES for part in (one.what, one.line))
