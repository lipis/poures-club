"""One hand against Gus Hansen, for the host, once a poker night is over and everything
is paid (Lipis, 2026-12-27).

Every hand here was really played: Gus against somebody in the main event of the 2007
Aussie Millions, which he won and wrote a book about (Every Hand Revealed). The host
sits in the place of whoever was against him, with their cards and their chips, and
has one move to make: put the chips in or keep them. Gus plays what he played. Then
the cards turn over and we hear what happened there in 2007.

- One hand a night (PokerNight.gus), within OPEN_FOR of its end, and only when somebody
  closed it right: with money from two or more, and not one that had to close by itself.
  It is for whoever lives where the night was, who beats him to swap a card in the hand
  of their place (poker_house.py), or else for its host. Everybody else who played that
  night sees it live on their own phone (control/gus_hand.py) and shouts one of the two
  moves until it is made.
- The right move is the one that worked out, whatever the odds said: going in where the
  chips came home, keeping them where they were lost. That is beating Gus. In half of
  the hands it is the one and in half the other, and a coin says which half the next one
  comes from, so there is nothing to count on.
- The page knows nothing of Gus's cards, of what is still to be dealt or of who sat
  there before the host moves.

The facts come from the live reports of pokernews.com and cardplayer.com of 14 to 19
January 2007, from what Gus and Jimmy Fricke said of these hands themselves
(infocielo.com, CardPlayer's The Scoop, the 2+2 forum) and from the public pages of the
book. The words are ours. What nobody wrote down stays unknown here too: a suit, a card
or a stack that isn't known is left out, never made up. The odds are worked out over
every way the board could still come (tests/poker_gus_test.py)."""

import collections
from datetime import date
from datetime import timedelta
import random

import poker
import poker_stats

EVENT = 'Aussie Millions 2007'
ENTRIES = 747  # players, 20,000 chips each
IN_THE_BOOK = 329  # hands
BOOK = 'Every Hand Revealed'
BOOK_URL = 'https://www.penguinrandomhouse.com/books/465045/every-hand-revealed-by-gus-hansen/'

OPEN_FOR = timedelta(hours=24)  # after the night closed
GO, STAY = 'go', 'stay'  # the two moves: the chips in, or not

# In their order in the deck of the site's icons (bi-suit-…-fill).
SUITS = {'s': 'spade', 'h': 'heart', 'd': 'diamond', 'c': 'club'}


def cards(text):
  """'Ks T? ??' -> (('K', 'spade'), ('10', None), (None, None)): a card whose suit
  nobody wrote down, and one that nobody wrote down at all."""
  return tuple(
    (None if one[0] == '?' else one[0].replace('T', '10'), SUITS.get(one[1]))
    for one in text.split()
  )


# Who really sat there: their name, their flag (flag-icons), where they finished, what
# they won in Australian dollars, and a word about them.
Seat = collections.namedtuple('Seat', 'name flag place prize line')
SEATS = {
  'nobody': Seat(
    None, None, None, None, 'Το όνομα δεν το βρήκαμε πουθενά. Αν το ξέρεις, πες το μας.'
  ),
  'barron': Seat('Alvin Barron', None, None, None, 'Πληρώνονταν οι 80 πρώτοι, και ήταν μέσα.'),
  'wasicka': Seat(
    'Paul Wasicka',
    'us',
    12,
    120000,
    'Πέντε μήνες πριν είχε βγει δεύτερος στο Main Event του WSOP.',
  ),
  'boatman': Seat(
    'Ross Boatman', 'gb-eng', 26, 40000, 'Από τους Hendon Mob, μια παρέα από το Λονδίνο.'
  ),
  'vogl': Seat('Hans Martin Vogl', 'de', 5, 400000, None),
  'fletcher': Seat('Patrick Fletcher', None, 14, 90000, None),
  'fricke': Seat(
    'Jimmy Fricke', 'us', 2, 1000000, 'Ήταν 19 χρονών. Στο internet τον ήξεραν ως Gobboboy.'
  ),
  'dunwoodie': Seat('Sean Dunwoodie', None, None, None, 'Βγήκε τη δεύτερη μέρα.'),
  'nelson': Seat(
    'Lee Nelson', 'nz', 36, 27500, 'Είχε κερδίσει το ίδιο τουρνουά την προηγούμενη χρονιά.'
  ),
  'goldfarb': Seat('Robert Goldfarb', None, 17, 90000, None),
  'antonius': Seat(
    'Patrik Antonius', 'fi', 13, 90000, 'Πριν από το πόκερ ήταν τενίστας και προπονητής τένις.'
  ),
  'gazes': Seat('Kristy Gazes', 'us', 7, 220000, 'Η μόνη γυναίκα στο τελικό τραπέζι.'),
  'karam': Seat('Marc Karam', 'ca', 6, 300000, None),
}

# The chips on the table and when they were counted (COUNTED). about: whoever counted
# them said "about". others: (name, chips) of the rest of the table.
Stacks = collections.namedtuple('Stacks', 'when yours his others about', defaults=((), False))
COUNTED = {
  'hand': 'Λίγο πριν από αυτό το χέρι',
  'day': 'Στην αρχή της μέρας',
  'final': 'Στην αρχή του τελικού τραπεζιού',
}
FINAL_TABLE = (
  ('Black', 2100000),
  ('Gazes', 1050000),
  ('Colman', 785000),
  ('Karam', 535000),
  ('Vogl', 455000),
)


def final_table(yours, *out):
  """The stacks of the final table, without whoever is out by now."""
  others = tuple(one for one in FINAL_TABLE if one[0] not in out)
  if yours != 5175000:
    others = (('Fricke', 5175000), *others)
  return Stacks('final', yours, 4845000, others)


# key: what a night keeps, so never rename one. day, left (players still in), blinds
# (small, big, ante) and table: where we are. yours, his, board: the cards, shown of
# the board being out when it's time to move. go, stay: the two moves, (what, chips).
# gus: what he did. wins: going in was right. odds: (yours, his) in %, at that moment.
# scene: what the table reads before the move, told: what happened in 2007. All of
# it says "we": the whole table is one team, so the host and the rest read the same.
# seat: who sat there. book: its number in the book, where somebody has written it.
Hand = collections.namedtuple(
  'Hand',
  'key day left blinds table yours his board shown go stay gus wins odds stacks scene told'
  ' seat book',
  defaults=(None,),
)

ALL_IN, CALL, FOLD, CHECK, BET, RAISE = 'All in', 'Call', 'Fold', 'Check', 'Bet', 'Raise'
FINAL, ON_TV = 'final', 'tv'  # a table with no number
DAY_1, DAY_2, DAY_3, DAY_4, DAY_5 = (date(2007, 1, day) for day in range(15, 20))

# In the order they were played.
HANDS = (
  Hand(
    key='tens',
    day=DAY_1,
    left=None,
    blinds=(400, 800, 100),
    table=None,
    yours=cards('T? T?'),
    his=cards('Jc 3c'),
    board=cards('Jh 8c 6s'),
    shown=3,
    go=(BET, 6000),
    stay=(CHECK, None),
    gus=(FOLD, None),
    wins=True,
    odds=(11, 89),
    stacks=Stacks('hand', 22600, 73400),
    scene='Είμαστε στο big blind. Ο Gus άνοιξε στα 2.500 και πληρώσαμε. Το flop έχει'
    ' βαλέ, και μιλάμε πρώτοι.',
    told='Το 2007 μπήκαν 6.000. Ο Gus είχε βαλέ και ήταν μπροστά, αλλά τον πέταξε'
    ' ανοιχτό. Μετά είδε τα δύο δεκάρια.',
    seat='nobody',
    book=38,
  ),
  Hand(
    key='dunwoodie',
    day=DAY_2,
    left=None,
    blinds=(1200, 2400, 400),
    table=13,
    yours=cards('Qh Th'),
    his=cards('As Kc'),
    board=cards('?? ?? ?? ?? ??'),
    shown=0,
    go=(CALL, None),
    stay=(FOLD, None),
    gus=(ALL_IN, None),
    wins=False,
    odds=(40, 60),
    stacks=None,
    scene='Δεύτερη μέρα. Ανοίξαμε στα 7.400 από το cutoff, και ο Gus στο κουμπί τα βάζει όλα.',
    told='Το 2007 πληρώθηκε. Ο Gus είχε άσο και ρήγα, τίποτα δεν βοήθησε, και η θέση άδειασε.',
    seat='dunwoodie',
  ),
  Hand(
    key='barron-aj',
    day=DAY_3,
    left=80,
    blinds=(3000, 6000, 500),
    table=13,
    yours=cards('As Js'),
    his=cards('Q? 6?'),
    board=cards('A? ?? ?? ?? ??'),
    shown=0,
    go=(ALL_IN, None),
    stay=(FOLD, None),
    gus=(CALL, None),
    wins=True,
    odds=(65, 34),
    stacks=Stacks(
      'day',
      66500,
      562500,
      (
        ('Seal', 514000),
        ('Varoxis', 164000),
        ('Prager', 143000),
        ('Sexton', 96000),
        ('Bobik', 83500),
        ('Kallinicos', 35000),
      ),
    ),
    scene='Η τρίτη μέρα μόλις άρχισε. Ο Gus έχει τις πιο πολλές μάρκες στο τραπέζι, κι'
    ' εμείς από τις πιο λίγες.',
    told='Το 2007 μπήκαν όλα. Ο Gus πλήρωσε με ντάμα και εξάρι, στο flop ήρθε άσος, και'
    ' οι μάρκες διπλασιάστηκαν.',
    seat='barron',
  ),
  Hand(
    key='nelson-k9',
    day=DAY_3,
    left=36,
    blinds=(5000, 10000, 1000),
    table=None,
    yours=cards('Kc 9c'),
    his=cards('Ac Qs'),
    board=cards('Qc Qh 4c Jh 3h'),
    shown=3,
    go=(ALL_IN, None),
    stay=(FOLD, None),
    gus=(CALL, None),
    wins=False,
    odds=(23, 77),
    stacks=Stacks('day', 192000, 562500),
    scene='Έμειναν 36. Το flop έχει δύο ντάμες και δύο σπαθιά. Με ένα σπαθί ακόμα κάνουμε χρώμα.',
    told='Το 2007 μπήκαν όλα. Ο Gus είχε την τρίτη ντάμα, και το σπαθί δεν ήρθε ποτέ.',
    seat='nelson',
  ),
  Hand(
    key='wasicka-77',
    day=DAY_3,
    left=32,
    blinds=(5000, 10000, 1000),
    table=None,
    yours=cards('7s 7c'),
    his=cards('4h 4d'),
    board=cards('Kd Jh 6s 3h 7d'),
    shown=0,
    go=(ALL_IN, 250000),
    stay=(FOLD, None),
    gus=(CALL, None),
    wins=True,
    odds=(80, 19),
    stacks=Stacks('hand', 250000, 750000, about=True),
    scene='Έμειναν 32, έξι σε κάθε τραπέζι. Μας έρχονται δύο εφτάρια, και ο Gus έχει'
    ' τριπλάσιες μάρκες από εμάς.',
    told='Το 2007 μπήκαν όλα. Ο Gus πλήρωσε με δύο τεσσάρια και δεν βρήκε τρίτο. Στο'
    ' river ήρθε κι ένα εφτάρι, και το pot ήταν 500.000.',
    seat='wasicka',
  ),
  Hand(
    key='boatman-a9',
    day=DAY_3,
    left=30,
    blinds=(5000, 10000, 1000),
    table=None,
    yours=cards('Ac 9d'),
    his=cards('Ad 6h'),
    board=cards('Th 4h 3h 9s As'),
    shown=0,
    go=(ALL_IN, 128000),
    stay=(FOLD, None),
    gus=(CALL, None),
    wins=True,
    odds=(61, 24),
    stacks=Stacks('hand', 128000, None),
    scene='Έμειναν 30. Μιλάμε δύο θέσεις πριν το κουμπί, με 128.000 μπροστά μας. Ο Gus'
    ' περιμένει πίσω μας.',
    told='Το 2007 μπήκαν όλα. Ο Gus πλήρωσε με άσο και εξάρι, στο turn ήρθε το εννιάρι,'
    ' και οι μάρκες έγιναν 256.000.',
    seat='boatman',
    book=141,
  ),
  Hand(
    key='boatman-at',
    day=DAY_3,
    left=26,
    blinds=(6000, 12000, 2000),
    table=None,
    yours=cards('Ac Tc'),
    his=cards('6d 6h'),
    board=cards('Ad 6c 9h ?? ??'),
    shown=3,
    go=(ALL_IN, None),
    stay=(FOLD, None),
    gus=(CALL, None),
    wins=False,
    odds=(7, 93),
    stacks=None,
    scene='Έμειναν 26. Έχουμε άσο και δεκάρι, και στο flop έρχεται κι άλλος άσος. Ο Gus ποντάρει.',
    told='Το 2007 μπήκαν όλα. Ο Gus πλήρωσε: είχε δύο εξάρια και είχε βρει το τρίτο στο flop.',
    seat='boatman',
  ),
  Hand(
    key='goldfarb-ak',
    day=DAY_3,
    left=17,
    blinds=(10000, 20000, 3000),
    table=ON_TV,
    yours=cards('As Ks'),
    his=cards('J? J?'),
    board=cards('9c 3d 2d 8h 6d'),
    shown=0,
    go=(ALL_IN, 331000),
    stay=(FOLD, None),
    gus=(CALL, None),
    wins=False,
    odds=(41, 35),
    stacks=None,
    scene='Έμειναν 17. Ο Gus ανοίγει στα 66.000 και ένας άλλος τα βάζει όλα. Έχουμε άσο'
    ' και ρήγα μπαστούνια.',
    told='Το 2007 μπήκαν κι αυτά. Ο Gus είπε ότι μάλλον έχει το συνηθισμένο του 18% και'
    ' πλήρωσε με δύο βαλέδες. Έβγαλε δύο παίχτες με τη μία.',
    seat='goldfarb',
  ),
  Hand(
    key='vogl-shove',
    day=DAY_3,
    left=None,
    blinds=(10000, 20000, 3000),
    table=ON_TV,
    yours=cards('?? ??'),
    his=cards('Ac Kc'),
    board=(),
    shown=0,
    go=(ALL_IN, 875000),
    stay=(FOLD, None),
    gus=(FOLD, None),
    wins=True,
    odds=None,
    stacks=Stacks('hand', 875000, 1400000),
    scene='Μπροστά στις κάμερες. Ο Gus ανοίγει πρώτος, στα 66.000, κι είμαστε στο big'
    ' blind. Τα φύλλα αυτής της θέσης δεν τα έδειξε ποτέ κανείς, οπότε παίζουμε στα τυφλά.',
    told='Το 2007 αυτή η θέση το σκέφτηκε αρκετά λεπτά και τα έβαλε όλα. Ο Gus έπρεπε να'
    ' πληρώσει άλλες 809.000. Πέταξε άσο και ρήγα.',
    seat='vogl',
  ),
  Hand(
    key='fletcher-at',
    day=DAY_3,
    left=15,
    blinds=(10000, 20000, 3000),
    table=None,
    yours=cards('As Td'),
    his=cards('3c 3d'),
    board=cards('5c Ks 5d Th ??'),
    shown=0,
    go=(ALL_IN, 200000),
    stay=(FOLD, None),
    gus=(CALL, None),
    wins=True,
    odds=(47, 52),
    stacks=Stacks('hand', 200000, None, about=True),
    scene='Έμειναν 15, στα τελευταία χέρια της μέρας. Έχουμε γύρω στις 200.000: δέκα big blinds.',
    told='Το 2007 μπήκαν όλα. Ο Gus πλήρωσε με δύο τριάρια, στο turn ήρθε δεκάρι, και οι'
    ' μάρκες έγιναν 405.000.',
    seat='fletcher',
  ),
  Hand(
    key='antonius-a8',
    day=DAY_4,
    left=13,
    blinds=(12000, 24000, 4000),
    table=13,
    yours=cards('Ah 8h'),
    his=cards('Js Jc'),
    board=cards('As Jh 9h Qc 8s'),
    shown=3,
    go=(ALL_IN, None),
    stay=(FOLD, None),
    gus=(CALL, None),
    wins=False,
    odds=(31, 69),
    stacks=Stacks(
      'day',
      1637000,
      1861000,
      (('Karam', 1249000), ('Glassl', 464000), ('Huntly', 449000)),
    ),
    scene='Έμειναν 13. Στο flop έχουμε ζευγάρι άσους, και με μία κούπα ακόμα κάνουμε χρώμα.'
    ' Ο Gus ποντάρει 500.000.',
    told='Το 2007 μπήκαν όλα στη στιγμή, και ο Gus πλήρωσε το ίδιο γρήγορα. Είχε τρεις'
    ' βαλέδες, και η κούπα δεν ήρθε.',
    seat='antonius',
  ),
  Hand(
    key='gazes-aq',
    day=DAY_5,
    left=7,
    blinds=(15000, 30000, 5000),
    table=FINAL,
    yours=cards('Ah Qh'),
    his=cards('9h 9c'),
    board=cards('Jd 8h 5s 2d 4s'),
    shown=0,
    go=(ALL_IN, 1040000),
    stay=(FOLD, None),
    gus=(CALL, None),
    wins=False,
    odds=(47, 53),
    stacks=final_table(1050000, 'Gazes'),
    scene='Έμειναν εφτά. Ανοίξαμε στα 100.000. Ο Gus ρώτησε πόσα έχουμε ακόμα, το'
    ' σκέφτηκε δύο λεπτά και ανέβασε στα 380.000.',
    told='Το 2007 μπήκαν όλα. Ο Gus πλήρωσε άλλες 660.000 με δύο εννιάρια, και τα εννιάρια'
    ' άντεξαν.',
    seat='gazes',
  ),
  Hand(
    key='fricke-aj',
    day=DAY_5,
    left=6,
    blinds=(15000, 30000, 5000),
    table=FINAL,
    yours=cards('Ad Jc'),
    his=cards('3s 2s'),
    board=cards('8h 4s 3c Qd Ac'),
    shown=5,
    go=(CALL, 770000),
    stay=(FOLD, None),
    gus=(BET, 770000),
    wins=True,
    odds=(100, 0),
    stacks=final_table(5175000, 'Gazes'),
    scene='Έμειναν έξι. Πληρώσαμε τον Gus πριν το flop, στο flop και στο turn, χωρίς ούτε'
    ' ζευγάρι. Στο river έρχεται άσος. Ο Gus το σκέφτεται δύο λεπτά και ποντάρει 770.000.',
    told='Το 2007 πληρώθηκαν. Ο Gus μπλόφαρε με ένα ζευγάρι τριάρια, και το pot ήταν 2,5'
    ' εκατομμύρια.',
    seat='fricke',
  ),
  Hand(
    key='vogl-jj',
    day=DAY_5,
    left=6,
    blinds=(20000, 40000, 5000),
    table=FINAL,
    yours=cards('Js Jd'),
    his=cards('Ks 5s'),
    board=cards('?? ?? ?? ?? ??'),
    shown=0,
    go=(ALL_IN, None),
    stay=(FOLD, None),
    gus=(CALL, None),
    wins=True,
    odds=(68, 31),
    stacks=final_table(455000, 'Gazes', 'Vogl'),
    scene='Έμειναν έξι και έχουμε λίγες μάρκες. Ο Gus ανεβάζει, και μας έρχονται δύο βαλέδες.',
    told='Το 2007 μπήκαν όλα. Ο Gus πλήρωσε άλλες 265.000 με ρήγα και πεντάρι. Οι βαλέδες'
    ' άντεξαν, και οι μάρκες διπλασιάστηκαν.',
    seat='vogl',
  ),
  Hand(
    key='karam-kj',
    day=DAY_5,
    left=6,
    blinds=(20000, 40000, 5000),
    table=FINAL,
    yours=cards('Kc Jd'),
    his=cards('Ac 9s'),
    board=cards('Th 8d 5s 9d 4c'),
    shown=0,
    go=(ALL_IN, None),
    stay=(FOLD, None),
    gus=(CALL, None),
    wins=False,
    odds=(41, 58),
    stacks=final_table(535000, 'Gazes', 'Karam'),
    scene='Έμειναν έξι. Τα blinds μόλις ανέβηκαν στα 20.000/40.000, και μιλάμε πρώτοι.',
    told='Το 2007 μπήκαν όλα. Ο Gus το σκέφτηκε, πλήρωσε με άσο και εννιάρι, και έφτασε'
    ' τις 4.700.000 μάρκες.',
    seat='karam',
  ),
  Hand(
    key='fricke-raise',
    day=DAY_5,
    left=3,
    blinds=(30000, 60000, 5000),
    table=FINAL,
    yours=cards('K? Q?'),
    his=cards('K? Q?'),
    board=cards('Ah Ts 6c'),
    shown=3,
    go=(RAISE, 1600000),
    stay=(FOLD, None),
    gus=(FOLD, None),
    wins=True,
    odds=None,
    stacks=Stacks('hand', 6305000, 4800000, (('Black', 4145000),)),
    scene='Έμειναν τρεις. Ανοίξαμε στα 250.000, ο Gus ανέβασε στα 500.000 και πληρώσαμε. Το'
    ' flop δεν μας έδωσε τίποτα. Ο Gus ποντάρει 800.000.',
    told='Το 2007 αυτή η θέση το σκέφτηκε τρία λεπτά και ανέβασε στα 1.600.000 με το'
    ' τίποτα. Ο Gus πέταξε αμέσως τα ίδια ακριβώς φύλλα: ρήγα και ντάμα.',
    seat='fricke',
  ),
  Hand(
    key='fricke-kqh',
    day=DAY_5,
    left=2,
    blinds=None,
    table=FINAL,
    yours=cards('Kh Qh'),
    his=cards('As 2s'),
    board=cards('Ac Ks 7h 8c 5c'),
    shown=4,
    go=(CALL, None),
    stay=(FOLD, None),
    gus=(ALL_IN, None),
    wins=False,
    odds=(11, 89),
    stacks=Stacks('hand', 11175000, 3770000),
    scene='Μένουμε εμείς και ο Gus, με τριπλάσιες μάρκες από εκείνον. Έχουμε ζευγάρι ρήγες,'
    ' αλλά το flop έχει άσο. Εκεί πληρώσαμε 350.000, και στο turn ο Gus τα βάζει όλα.',
    told='Το 2007 πληρώθηκε, μετά από τέσσερα λεπτά. Ο Gus είχε τον άσο, διπλασιάστηκε, και'
    ' από εκεί γύρισε το παιχνίδι.',
    seat='fricke',
  ),
  Hand(
    key='fricke-straight',
    day=DAY_5,
    left=2,
    blinds=None,
    table=FINAL,
    yours=cards('Kd Qc'),
    his=cards('Ah Kh'),
    board=cards('Jd Td Th Ts 9c'),
    shown=3,
    go=(ALL_IN, 4300000),
    stay=(FOLD, None),
    gus=(CALL, None),
    wins=True,
    odds=(29, 69),
    stacks=Stacks('hand', 4480000, 10465000),
    scene='Μένουμε εμείς και ο Gus. Πληρώσαμε 425.000 πριν το flop, και τώρα ποντάρει άλλες'
    ' 500.000. Με άσο ή εννιάρι κάνουμε κέντα.',
    told='Το 2007 μπήκαν όλα. Ο Gus μουρμούρισε ότι ίσως είναι το χειρότερο call που έγινε'
    ' ποτέ, και πλήρωσε με άσο και ρήγα. Στο river ήρθε το εννιάρι.',
    seat='fricke',
  ),
  Hand(
    key='fricke-q9',
    day=DAY_5,
    left=2,
    blinds=None,
    table=FINAL,
    yours=cards('Qh 9s'),
    his=cards('Ks Th'),
    board=cards('Kd Jc 6s 5c 6h'),
    shown=3,
    go=(ALL_IN, None),
    stay=(FOLD, None),
    gus=(CALL, None),
    wins=False,
    odds=(13, 87),
    stacks=Stacks('hand', 10500000, 4400000, about=True),
    scene='Μένουμε εμείς και ο Gus. Για κέντα μας λείπει ένα δεκάρι. Ο Gus έχει ήδη ποντάρει.',
    told='Το 2007 μπήκαν όλα. Ο Gus πλήρωσε με ζευγάρι ρήγες, και ένα από τα δεκάρια το'
    ' είχε εκείνος. Διπλασιάστηκε.',
    seat='fricke',
    book=315,
  ),
  Hand(
    key='fricke-97',
    day=DAY_5,
    left=2,
    blinds=(60000, 120000, 10000),
    table=FINAL,
    yours=cards('9c 7c'),
    his=cards('Ac Ah'),
    board=cards('Qd 8d 6c 2c 9s'),
    shown=3,
    go=(ALL_IN, None),
    stay=(FOLD, None),
    gus=(CALL, None),
    wins=False,
    odds=(36, 64),
    stacks=Stacks('hand', 3595000, 11350000),
    scene='Μένουμε εμείς και ο Gus. Ανέβασε πριν το flop και πληρώσαμε. Με πεντάρι ή δεκάρι'
    ' κάνουμε κέντα. Κάναμε check, και ο Gus ποντάρει 1.000.000.',
    told='Το 2007 μπήκαν όλα. Ο Gus είχε δύο άσους και πλήρωσε στη στιγμή. Ήταν το'
    ' τελευταίο χέρι του τουρνουά: πήρε τον τίτλο και 1.500.000 δολάρια Αυστραλίας.',
    seat='fricke',
    book=329,
  ),
)
BY_KEY = {hand.key: hand for hand in HANDS}
# The demo plays only these, and a real night takes them last: whoever tries the demo
# shouldn't know the hand of their own night.
DEMO = ('wasicka-77', 'boatman-a9', 'vogl-jj', 'nelson-k9', 'karam-kj', 'gazes-aq')


def right(hand):
  """The move that beats Gus."""
  return GO if hand.wins else STAY


def pick(dealt, rng=random):
  """The hand of a real night. `dealt` has the keys of those that earlier ones had:
  none comes up again before all of its half have."""
  times = collections.Counter(dealt)
  wins = rng.random() < 0.5
  turn = {hand.key: (times[hand.key], hand.key in DEMO) for hand in HANDS if hand.wins == wins}
  first = min(turn.values())
  return BY_KEY[rng.choice([key for key in turn if turn[key] == first])]


def pick_demo(dealt, rng=random):
  times = collections.Counter(dealt)
  first = min(times[key] for key in DEMO)
  return BY_KEY[rng.choice([key for key in DEMO if times[key] == first])]


###############################################################################
# The hand of a night, PokerNight.gus: {'hand': its key, 'player': the id of who plays,
# 'dealt': when, 'shouts': {player id: a move}}, and once they have moved 'move',
# 'moved' and 'won'. A demo keeps every hand it has had in 'seen'.
###############################################################################
OVER = 'gus-over'  # too late: the move is made
NOT_NOW = 'gus-not-now'  # there is no hand to be had
# A demo's voices, in seconds: when the first one shouts, and how far apart the rest are.
FIRST_VOICE, NEXT_VOICE = 3, 2


def is_try(night_db):
  """A demo, or the rehearsal of a special night: it never counts, and it plays only
  the hands of DEMO."""
  return bool(night_db.demo or night_db.rehearsal)


def offered(night_db, now):
  """Whether the hand of this night is still to be dealt."""
  if night_db.status != 'closed' or night_db.gus:
    return False
  if is_try(night_db):
    return True
  if night_db.forgotten or not night_db.closed or now - night_db.closed >= OPEN_FOR:
    return False
  return len(poker_stats.money_of(night_db)) >= 2


def thinking(night_db):
  """The cards are out and the move isn't made."""
  return bool(night_db.status == 'closed' and night_db.gus and not night_db.gus.get('move'))


def deal(night_db, hand, player_id, now):
  """Whoever plays sits down. Once a night, and as often as they like in a demo.
  Returns an error code, or None."""
  before = night_db.gus or {}
  if not offered(night_db, now) and not (is_try(night_db) and before.get('move')):
    return None if thinking(night_db) else NOT_NOW  # thinking: a second tap
  night_db.gus = {
    'hand': hand.key,
    'player': player_id,
    'dealt': poker.stamp(now),
    'shouts': {},
  }
  if is_try(night_db):
    night_db.gus['seen'] = before.get('seen', []) + [hand.key]
  return None


def voices(night_db, now):
  """{player id: the move they shout}. In a demo nobody else is there, so its players
  shout by themselves, one after the other: one phone is enough to see it all."""
  gus = night_db.gus
  said = dict(gus['shouts'])
  if gus.get('move') or not is_try(night_db):
    return said
  gone = (now - poker.parse_time(gus['dealt'])).total_seconds()
  others = [player['id'] for player in night_db.players if player['id'] != gus['player']]
  for place, player_id in enumerate(others):
    if gone >= FIRST_VOICE + place * NEXT_VOICE and player_id not in said:
      said[player_id] = random.Random(gus['hand'] + player_id).choice((GO, STAY))
  return said


def shout(night_db, player_id, what):
  """Everybody of that night but whoever plays. Another shout takes the place of the one
  before it."""
  if what not in (GO, STAY):
    return NOT_NOW
  if not thinking(night_db):
    return OVER
  gus = night_db.gus
  if player_id == gus['player'] or not poker.find(night_db.players, player_id):
    return 'not-yours'
  gus['shouts'][player_id] = what
  return None


def renamed(night_db, old_id, new_id):
  """A guest turned out to be a member: so did their shout."""
  shouts = (night_db.gus or {}).get('shouts', {})
  if old_id in shouts:
    shouts[new_id] = shouts.pop(old_id)


def move(night_db, player_id, what, now):
  """The one move of whoever plays, for good."""
  gus = night_db.gus
  if not gus or what not in (GO, STAY):
    return NOT_NOW
  if player_id != gus['player']:
    return 'not-yours'
  if gus.get('move'):
    return None  # a second tap
  gus.update(
    shouts=voices(night_db, now),
    move=what,
    moved=poker.stamp(now),
    won=what == right(BY_KEY[gus['hand']]),
  )
  return None


def seconds(gus):
  """How long they thought about it."""
  return int((poker.parse_time(gus['moved']) - poker.parse_time(gus['dealt'])).total_seconds())


def crowd(shouts):
  """What most of the table shouted: a move, 'both' when it was split, '' for nobody."""
  count = collections.Counter(shouts.values())
  if count[GO] == count[STAY]:
    return 'both' if count[GO] else ''
  return GO if count[GO] > count[STAY] else STAY


# What to say of the table afterwards: (it was right, the player went along with it).
CROWD = {
  (True, True): 'Το τραπέζι φώναξε {move}, και είχε δίκιο.',
  (True, False): 'Το τραπέζι φώναξε {move} και είχε δίκιο, αλλά ποιος ακούει;',
  (False, True): 'Το τραπέζι φώναξε {move}. Το χάσαμε όλοι μαζί.',
  (False, False): 'Το τραπέζι φώναξε {move}. Ευτυχώς που δεν το άκουσε κανείς.',
}
CROWD_SPLIT = 'Το τραπέζι κόπηκε στα δύο: {go}, {stay}.'


def tally(nights):
  """{user id: (hands, won)} of every member who has played one on a real night."""
  found = {}
  for night_db in nights:
    gus = night_db.gus or {}
    if gus.get('move') and not is_try(night_db):
      user_id = int(gus['player'][1:])
      hands, won = found.get(user_id, (0, 0))
      found[user_id] = (hands + 1, won + bool(gus['won']))
  return found
