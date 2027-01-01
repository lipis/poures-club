"""The tour of the clubs (/tour/, issue 238): story slides, a few for every
club that is open, as if whoever is looking were its member. A closed one
(clubs.CLOSED) shows only its door. Founders get
their own version, with where it all started and what a founder has. After the
clubs come the teams, and for whoever is in them (summit_crew.py) the summits: they
aren't a club, and everything in their slides is made up.

Plain module: no App Engine imports. The words are here and the pictures in
templates/tour.html: a slide's `art` names the block that draws it. Greek
source text with English in i18n.EN.
"""

import collections
import datetime

import clubs
import summits

# Admin > Members marks who saw the tour until this day (Lipis, 2026-12-22).
MARK_UNTIL = datetime.date(2026, 12, 31)

# id: unique, kept in the browser to carry on from. club: a clubs.CLUBS key
# or '' outside the clubs. art: which picture goes with it.
Slide = collections.namedtuple('Slide', 'id club art title text')


def _slide(club, art, title, text):
  return Slide('%s-%s' % (club, art) if club else art, club, art, title, text)


HELLO = _slide(
  '',
  'hello',
  'Μια βόλτα στα club μας',
  'Σε κάθε στάση κάνουμε πως είσαι μέλος, για να δεις τι παίζεται εκεί. Κρατάει λίγα λεπτά.',
)
HELLO_FOUNDER = HELLO._replace(
  title='{name}, αυτή είναι δική σου',
  text='Ήσουν εκεί από την αρχή. Πάμε να δεις τι έγινε αυτό που ξεκινήσαμε το {founded}. Κρατάει λίγα λεπτά.',
)
HELLO_NEW = HELLO._replace(title='Καλώς ήρθες, {name}')
DEC = _slide(
  '',
  'dec',
  'Dec, Ναυαρίνου, {founded}',
  'Το Warcraft III μόλις είχε βγει και κανείς δεν σηκώθηκε για μέρες. Από εκείνο το internet café βγήκαν όλα τα club που θα δεις τώρα.',
)
PERKS = _slide(
  '',
  'perks',
  'Τι έχεις σαν ιδρυτής',
  'Λίγα πράγματα, για όσους ήταν εκεί από την αρχή.',
)
END = _slide(
  '',
  'end',
  'Αυτά είναι τα club μας',
  'Ζήτα όποιο θέλεις και σου ανοίγει ο αρχηγός του. Την ξενάγηση τη βρίσκεις πάντα στη σελίδα με τα club.',
)
END_LOCKED = END._replace(
  text='Δεν παίρνουμε νέα μέλη προς το παρόν. Την ξενάγηση τη βρίσκεις πάντα στη σελίδα με τα club.'
)
END_FOUNDER = END._replace(
  title='{years} χρόνια μετά, ακόμα εδώ',
  text='Χωρίς εσάς δεν θα υπήρχε τίποτα από αυτά. Την ξενάγηση τη βρίσκεις πάντα στη σελίδα με τα club.',
)

# Every club opens with its cover. Tennis is the main event: more slides.
STOPS = {
  clubs.TENNIS: [
    (
      'cover',
      'Τένις',
      'Το κύριο club μας. Όλοι οι αγώνες από το {tennis_year}, με Elo για τον καθένα.',
    ),
    (
      'elo',
      'Κάθε σετ μετράει',
      'Γράφεις τον αγώνα και το Elo σας αλλάζει. Όσο πιο ψηλά είναι ο άλλος, τόσο περισσότερα κερδίζεις.',
    ),
    (
      'bet',
      'Βάλε ένα στοίχημα',
      'Πόσα σετ ο καθένας, κι όποιος κερδίσει κερνάει δείπνο για δύο. Ο άλλος δέχεται, κάνει αντιπρόταση ή είναι Κότα.',
    ),
    (
      'slam',
      'Slam με ζωντανή κλήρωση',
      'Τα κανονικά μας τουρνουά. Κάθε σετ που κερδίζεις μέσα στη χρονιά δίνει και πόντους στο Race, και οι πρώτοι παίζουν στα Poures Finals.',
    ),
    (
      'page',
      'Μια σελίδα όλη δική σου',
      'Το Elo σου στον χρόνο, τα σερί σου, head-to-head με τον καθένα και μια κάρτα για να τη στέλνεις όπου θέλεις.',
    ),
  ],
  clubs.POKER: [
    (
      'cover',
      'Κάπου κάτω από τη Νέα Υόρκη',
      'Από πάνω σερβίρουν μπίρα. Ό,τι γίνεται από κάτω μένει από κάτω, οπότε η ξενάγηση φτάνει μέχρι την πόρτα.',
    ),
  ],
  clubs.CHESS: [
    ('cover', 'Σκάκι', '{chess_games} παρτίδες μεταξύ μας στο chess.com, από το {chess_year}.'),
    (
      'board',
      'Όλες οι παρτίδες εδώ',
      'Βάζεις στο προφίλ σου το όνομά σου στο chess.com και οι παρτίδες σου με την παρέα έρχονται μόνες τους κάθε εβδομάδα.',
    ),
    (
      'elo',
      'Elo μόνο μεταξύ μας',
      'Μετράνε μόνο οι daily παρτίδες μεταξύ μας. Ό,τι κι αν λέει το chess.com, εδώ όλοι ξεκινάνε από το {chess_start}.',
    ),
  ],
  clubs.AGENTS: [
    ('cover', 'Agents', 'Πληρώνεις για AI agent; Μπαίνεις μόνο με πρόσκληση.'),
    (
      'terminal',
      'Εσύ δίνεις τις εντολές',
      'Ο agent γράφει τον κώδικα. Claude, Codex, Cursor, Gemini, ό,τι θέλεις, αρκεί να το πληρώνεις.',
    ),
  ],
  clubs.MARATHON: [
    ('cover', 'Μαραθώνιος', 'Για όσους τρέχουν, από το πρώτο χιλιόμετρο μέχρι τα 42.'),
    (
      'records',
      'Τα ρεκόρ σου, μόνα τους',
      'Τα ρεκόρ σου, από το Garmin, το Apple Watch ή το Strava σου, μπαίνουν σε μια κατάταξη για κάθε απόσταση.',
    ),
  ],
  clubs.CYCLING: [
    ('cover', 'Ποδήλατο', 'Για όσους ανεβαίνουν βουνά και το λένε ξεκούραση.'),
    (
      'records',
      'Ποιος ανέβηκε πιο ψηλά',
      'Τα 40 χιλιόμετρα, η πιο μεγάλη ανάβαση και η πιο μεγάλη διαδρομή, κατευθείαν από το ρολόι σου.',
    ),
  ],
  clubs.TRAILS: [
    (
      'cover',
      'Trails',
      'Για όσους βλέπουν βουνό και θέλουν να δουν τι έχει από πάνω, τρέχοντας ή περπατώντας.',
    ),
    (
      'records',
      'Εδώ μετράμε μέτρα προς τα πάνω',
      'Trail και πεζοπορίες από το ρολόι σου: πόσα υψομετρικά έκανες, πόσο ψηλά έφτασες, πόσο μακριά πήγες.',
    ),
  ],
  clubs.SNOW: [
    (
      'cover',
      'Χιόνι',
      'Για όσους κάνουν σκι και για όσους κάνουν snowboard. Στο λιφτ χωράνε όλοι.',
    ),
  ],
  clubs.BULLDOGS: [
    ('cover', 'Bulldogs', 'Για τους θαμώνες. Ένα μαγαζί μάς ξέρει όλους με το μικρό μας.'),
    (
      'glass',
      'Πατάς ένα ποτήρι και είσαι μέσα',
      'Όποιος πατήσει πρώτος ανοίγει τη βραδιά και οι άλλοι το μαθαίνουν στο κινητό τους. Λόγο δεν χρειάζεται, βρίσκουμε εμείς έναν.',
    ),
  ],
  clubs.STUDIO: [
    (
      'cover',
      'Studio',
      'Για όσους έχουν μπάντα, και για όσους απλώς ανεβάζουν την ένταση. Όλοι οι δίσκοι της κάθε μιας, από την αρχή ως το τέλος.',
    ),
  ],
  clubs.WARCRAFT: [
    ('cover', 'Warcraft III', 'Εκεί που ξεκίνησαν όλα, το {year}.'),
    (
      'race',
      'Διάλεξε τη φυλή σου',
      'Μπαίνει στο προφίλ σου και γίνεται η κάρτα σου στο club. Δοκίμασε μία, εδώ δεν αλλάζει τίποτα στ’ αλήθεια.',
    ),
  ],
}

# The teams (Lipis, 2026-12-27). Like the summits they are no club, so neither key is one
# of clubs.CLUBS and each has a line of its own in the template.
TEAMS = 'teams'
TEAM_SLIDE = _slide(
  TEAMS,
  'box',
  'Φτιάξε την ομάδα σου',
  'Προπονητής, βοηθός, ατζέντης: μέλη με δεύτερη δουλειά ή άνθρωποι από έξω που ψάχνουν παίχτη. Τους προσλαμβάνεις με ένα πάτημα και υπογράφουν. Με τρεις ήττες στη σειρά μιλάει η διοίκηση.',
)

# The summits, with nothing real in them. Nobody else hears about them here (Lipis,
# 2026-12-30: "Nothing goes public ever, only for members of summits").
SUMMITS = 'summits'
SUMMIT_SLIDES = [
  _slide(SUMMITS, *slide)
  for slide in [
    (
      'map',
      'Κάθε summit στον χάρτη',
      'Summit λέμε κάθε φορά που η παρέα φεύγει για κάπου. Τα βλέπουν μόνο όσοι είναι μέσα.',
    ),
    (
      'trip',
      'Μια σελίδα για το καθένα',
      'Ποιοι ήταν εκεί και οι φωτογραφίες όλων μαζί, μέρα με τη μέρα.',
    ),
    (
      'film',
      'Και στο τέλος γίνεται ταινία',
      'Πατάς ένα κουμπί και παίζουν όλες οι φωτογραφίες, με τίτλους τέλους για όσους ήταν εκεί.',
    ),
  ]
]
Spot = collections.namedtuple('Spot', 'name lat lon')
SPOTS = [
  Spot('Verbier', 46.096, 7.228),
  Spot('Porto', 41.158, -8.629),
  Spot('Malta', 35.899, 14.514),
  Spot('Stockholm', 59.329, 18.069),
  Spot('Rome', 41.893, 12.483),
  Spot('Tokyo', 35.677, 139.650),
]
SUMMIT_MAP = summits.chart(SPOTS, [spot.name for spot in SPOTS])


# The week on the blackboard of the Bulldogs: how many are in on each day, from today on.
WEEK = (3, 0, 5, 0, 0, 1, 0)


def slides(open_keys, founder=False, new=False, in_summits=False):
  """The slides in club order, for the clubs in open_keys that have a stop.
  new: they just signed in for the first time."""
  found = [HELLO_FOUNDER, DEC] if founder else [HELLO_NEW if new else HELLO]
  for key in clubs.KEYS:
    if key in open_keys:
      found += [_slide(key, art, title, text) for art, title, text in STOPS.get(key, [])]
  found += [TEAM_SLIDE, *(SUMMIT_SLIDES if in_summits else [])]
  if founder:
    return [*found, PERKS, END_FOUNDER]
  return [*found, END if clubs.any_open() else END_LOCKED]
