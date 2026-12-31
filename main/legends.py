"""Hidden tributes to the legends: /rafa/, /roger/, /nole/ and /fedal/, for
chess /magnus/ and /kasparov/, for poker /gus/, and for the marathon /kipchoge/.

Lipis, 2026-12-22: "in our hearts nadal is the goat", "for nole of course the
undisputed goat", and "all hidden": no page links here. Whoever knows the
address finds them, since 2026-12-28 search engines do too (Lipis), and since
2026-12-30 Poures TV has some of them between its public figures (Lipis).

A player's page is his own story: his rivals are not named and nothing is a
comparison or a "most ever". Fedal is the one page about two of them. Chess is
different (Lipis, 2026-12-23, "they're both ok with everything"): the pages of
Magnus and Kasparov share their CROSSOVER and link to each other, and an
opponent is named where the story needs him.

The Greek texts are translated on the page. The numbers come from
rolandgarros.com, atptour.com, usopen.org and Wikipedia. Rafa and Roger have
retired; Nole hasn't, so his are as of NOLE_UNTIL and need a look every year.
So do Magnus's (MAGNUS_UNTIL), after the World Rapid and Blitz of late December.
The chess ones come from Wikipedia, chess.com, chessgames.com and olimpbase.org.
Those of Gus come from Wikipedia, pokernews.com, cardplayer.com and espn.com, and
he still plays too (GUS_UNTIL).

Those of Eliud come from worldathletics.org, olympics.com and Wikipedia, and he still
runs (KIPCHOGE_UNTIL): another win of his is one more day in his Tree, one more year in
his slams, and if he moves the end of the road, a new finish. In 2019 he was the first
ever under two hours; since April 2026 he isn't the only one, so nothing on the page says
that he is, and 1:59:40 was never an official record.
"""

import collections
import functools
import json
import os
from datetime import date

import chess

import chess_club

NOLE_UNTIL = 2026
MAGNUS_UNTIL = 2026  # with that December's World Rapid and Blitz
GUS_UNTIL = 2026
KIPCHOGE_UNTIL = 2026
MARATHON = 42.195  # kilometres

# file in static/img/legends, what it shows, its page on Wikimedia Commons,
# the photographer and the licence (both must stay on the page).
Photo = collections.namedtuple('Photo', 'file alt page author licence')

# look: the colours of the page. shout: the big word, in the language lang.
# slams: (tournament, surface, the years he won it), the most won first.
# numbers: (number, what it counts), a string when it's an Elo (no thousands
# separator). moments: (year, heading, text).
# lessons: (icon, heading, text), under the heading learn. until: the year for
# the note. titles: the heading over the slams. games: chess games to replay.
# golds: everything else he won, shared firsts too, for the cabinet at the end of
# the page: (group, look, ((event, years), ...)). trolling: Trolling, his jokes.
# hand: a poker Hand to deal. tree: a Tree that grows with his years, in the place of the
# moments. pace: the seconds of his marathon, to run a hundred metres of it next to him.
Legend = collections.namedtuple(
  'Legend',
  'key name look kicker line shout lang photos slams numbers moments learn lessons play note'
  ' until titles games golds trolling hand tree pace',
  defaults=(None, '{count} Grand Slam', (), (), None, None, None, None),
)

# A famous game. side: his colour, the board is seen from there. moves: as in a
# PGN, checked by the tests. said: {move: what to say about it}, the move as
# '24w' or '16b', or 'start' for before the first one. shown: the move the board
# opens at, with some of the game still to come: Play goes on from there.
# brilliant: the moves that get a !! on the board. The side with the other
# colour lost, so its king falls at the end, unless it was a draw.
Game = collections.namedtuple(
  'Game',
  'key name where white black side moves said shown brilliant draw',
  defaults=(False,),
)
Game.__hash__ = lambda self: hash((self.key, self.moves))  # said is a dict

# His jokes and his manners, side by side with a game. jokes, respect: (icon,
# heading, text).
Trolling = collections.namedtuple('Trolling', 'jokes respect game')

# A famous poker hand, dealt street by street (site/hand.ts). his, other: (name,
# two cards). board: the five cards, each (rank, suit) like the rest. streets:
# (name, cards on the board, pot, his chance to win, the other's, text): the
# chances are in %, over every way the board could still come. shown: the street
# it opens at, with the best still to be dealt.
Hand = collections.namedtuple('Hand', 'name where his other board streets shown')

# His years as the kilometres of a marathon, with a tree that grows along them as the page
# is scrolled (site/nandi.ts). name, about: the heading and what is under it. start, finish:
# the days of its two ends. stops: (day, heading, text), a card for each. won: the days of
# the marathons he won, a flower for each. words: what the tree is there to say, in two
# sentences, said: as he said it, where: about that.
Tree = collections.namedtuple('Tree', 'name about start finish stops won words said where')

# What two of them did together. sides: (his page, his colour in the game, what
# he said about the other). moments: (year, heading, text). game: on their own
# pages too; the rest is only on the page of both, /crossover/. revenge: the
# second game. numbers: (what it counts, Magnus, Kasparov). lessons: as in Legend.
Crossover = collections.namedtuple('Crossover', 'sides moments game revenge line numbers lessons')

# Stockfish's evaluation of every position (bin/legend_evals.py).
EVALS_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'chess', 'legend_evals.json')

LICENCES = {
  'CC BY 2.0': 'https://creativecommons.org/licenses/by/2.0/',
  'CC BY 4.0': 'https://creativecommons.org/licenses/by/4.0/',
  'CC BY-SA 2.0': 'https://creativecommons.org/licenses/by-sa/2.0/',
  'CC BY-SA 3.0': 'https://creativecommons.org/licenses/by-sa/3.0/',
  'CC BY-SA 4.0': 'https://creativecommons.org/licenses/by-sa/4.0/',
}

RAFA = Legend(
  key='rafa',
  name='Rafa Nadal',
  look='clay',
  kicker='Στην καρδιά μας',
  line='Για τον Λύπη ο GOAT είναι ένας.',
  shout='¡Vamos!',
  lang='es',
  photos=(
    Photo(
      'rafa-1.jpg',
      'Ο Rafa στο χώμα του Roland Garros, 2012',
      'Rafael_Nadal_Roland_Garros_2012.jpg',
      'Yann Caradec',
      'CC BY-SA 2.0',
    ),
    Photo(
      'rafa-2.jpg',
      'Ο Rafa σερβίρει στο Roland Garros, 2011',
      'Rafael_Nadal_2011_Roland_Garros_2011.jpg',
      'Yann Caradec',
      'CC BY-SA 2.0',
    ),
  ),
  slams=(
    (
      'Roland Garros',
      'clay',
      (2005, 2006, 2007, 2008, 2010, 2011, 2012, 2013, 2014, 2017, 2018, 2019, 2020, 2022),
    ),
    ('US Open', 'hard', (2010, 2013, 2017, 2019)),
    ('Wimbledon', 'grass', (2008, 2010)),
    ('Australian Open', 'hard', (2009, 2022)),
  ),
  numbers=(
    (92, 'τίτλοι'),
    (63, 'τίτλοι στο χώμα'),
    (81, 'σερί νίκες στο χώμα'),
    (209, 'εβδομάδες στο No. 1'),
    (912, 'εβδομάδες σερί στο Top 10'),
    (1080, 'νίκες'),
    (5, 'Davis Cup με την Ισπανία'),
    (2, 'χρυσά ολυμπιακά μετάλλια'),
  ),
  moments=(
    (
      2005,
      'Το πρώτο',
      'Πρώτη φορά στο Roland Garros και το πήρε. Είχε κλείσει τα 19 δύο μέρες πριν.',
    ),
    (2008, 'Το καλοκαίρι', 'Παρίσι, Wimbledon και χρυσό στο Πεκίνο. Τον Αύγουστο ήταν No. 1.'),
    (
      2010,
      'Και τα τέσσερα',
      'Παρίσι, Wimbledon και Νέα Υόρκη στην ίδια χρονιά. Στα 24 του τα είχε όλα.',
    ),
    (2016, 'Χρυσό στο Ρίο', 'Δεύτερο ολυμπιακό χρυσό, στο διπλό με τον φίλο του Marc López.'),
    (
      2022,
      'Από το 0-2',
      'Τελικός στη Μελβούρνη, δύο σετ πίσω, και τον γύρισε. Τον Ιούνιο πήρε και το 14ο στο Παρίσι, στα 36.',
    ),
    (2025, 'Το αποτύπωμα', 'Το πέλμα του έμεινε για πάντα στο χώμα του Philippe-Chatrier.'),
  ),
  learn='Τι μαθαίνουμε από τον Rafa',
  lessons=(
    ('fire', 'Κάθε πόντος μετράει', 'Στο 0-40 ή στο match point, το ίδιο τρέξιμο.'),
    (
      'heart',
      '1.250 ρακέτες',
      'Δεν έσπασε ούτε μία. Να το θυμάσαι μετά το επόμενο διπλό λάθος σου.',
    ),
    (
      'cup-straw',
      'Τα μπουκάλια στη σειρά',
      'Δύο, μπροστά από τον πάγκο, με την ετικέτα προς το γήπεδο.',
    ),
    (
      'hand-index',
      'Γράφει με το δεξί',
      'Και παίζει με το αριστερό. Δικαιολογία για το backhand σου δεν υπάρχει.',
    ),
  ),
  play='Αρκετά διάβασες. Βρες αντίπαλο και παίξε κάθε πόντο σαν τον Rafa.',
  note=None,
)

ROGER = Legend(
  key='roger',
  name='Roger Federer',
  look='grass',
  kicker='Ο μαέστρος',
  line='Το τένις δεν έμοιαζε ποτέ τόσο εύκολο.',
  shout='Maestro!',
  lang='it',
  photos=(
    Photo(
      'roger-1.jpg',
      'Ο Roger στο Wimbledon, 2009',
      'Roger_Federer_(26_June_2009,_Wimbledon)_2_(crop-2).jpg',
      'Squeaky Knees',
      'CC BY 2.0',
    ),
    Photo(
      'roger-2.jpg',
      'Ο Roger στο χώμα της Ρώμης, 2016',
      'Federer_Slice_Backhand_return_-_crop_(27042964215).jpg',
      'JC',
      'CC BY-SA 2.0',
    ),
  ),
  slams=(
    ('Wimbledon', 'grass', (2003, 2004, 2005, 2006, 2007, 2009, 2012, 2017)),
    ('Australian Open', 'hard', (2004, 2006, 2007, 2010, 2017, 2018)),
    ('US Open', 'hard', (2004, 2005, 2006, 2007, 2008)),
    ('Roland Garros', 'clay', (2009,)),
  ),
  numbers=(
    (103, 'τίτλοι'),
    (310, 'εβδομάδες στο No. 1'),
    (237, 'από αυτές στη σειρά'),
    (65, 'σερί νίκες στο γρασίδι'),
    (23, 'ημιτελικοί Grand Slam στη σειρά'),
    (1251, 'νίκες'),
    (28, 'Masters 1000'),
    (6, 'ATP Finals'),
  ),
  moments=(
    (2003, 'Το πρώτο', 'Wimbledon, στα 21 του. Εκεί άρχισαν όλα.'),
    (
      2008,
      'Πέντε στη σειρά',
      'Πέμπτο συνεχόμενο US Open, έναν μήνα μετά το ολυμπιακό χρυσό στο διπλό με τον Stan Wawrinka.',
    ),
    (2009, 'Και τα τέσσερα', 'Πήρε και το Παρίσι. Έναν μήνα μετά, το έκτο του Wimbledon.'),
    (2012, 'Ξανά στην κορυφή', 'Έβδομο Wimbledon, και πάλι No. 1.'),
    (
      2017,
      'Η επιστροφή',
      'Έξι μήνες έξω με το γόνατο, και γύρισε στα 35 του για να πάρει τη Μελβούρνη. Μετά πήρε και το Wimbledon.',
    ),
    (2018, 'Το εικοστό', 'Μελβούρνη ξανά. Τον Φεβρουάριο ήταν No. 1 στα 36 του.'),
  ),
  learn='Τι μαθαίνουμε από τον Roger',
  lessons=(
    (
      'shield-check',
      '1.526 αγώνες',
      'Δεν εγκατέλειψε ποτέ στη μέση. Το «με πονάει λίγο ο ώμος» δεν μετράει.',
    ),
    (
      'house-heart',
      'Μάζευε μπάλες',
      'Ήταν ball boy στη Βασιλεία. Το ίδιο τουρνουά το πήρε δέκα φορές.',
    ),
    (
      'emoji-sunglasses',
      'Μικρός έσπαγε ρακέτες',
      'Μετά ηρέμησε, και τα πήρε όλα. Υπάρχει ελπίδα για όλους μας.',
    ),
    ('hand-index', 'Backhand με το ένα χέρι', 'Ωραίο να το βλέπεις. Εσύ κράτα τα δύο.'),
  ),
  play='Αρκετά διάβασες. Βρες αντίπαλο και κάν’ το να φαίνεται εύκολο, σαν τον Roger.',
  note=None,
)

NOLE = Legend(
  key='nole',
  name='Novak Djokovic',
  look='hard',
  kicker='Nole',
  line='Ο αδιαμφισβήτητος GOAT.',
  shout='Ajde!',
  lang='sr-Latn',
  photos=(
    Photo(
      'nole-1.jpg',
      'Ο Nole στο Wimbledon, 2019',
      'Novak_Djokovic_(48766973467).jpg',
      'Carine06',
      'CC BY-SA 2.0',
    ),
    Photo(
      'nole-2.jpg',
      'Ο Nole σερβίρει στο US Open, 2012',
      'Djokovic_trophy_pose_on_serve_(2)_(7861310456).jpg',
      'JC',
      'CC BY-SA 2.0',
    ),
  ),
  slams=(
    ('Australian Open', 'hard', (2008, 2011, 2012, 2013, 2015, 2016, 2019, 2020, 2021, 2023)),
    ('Wimbledon', 'grass', (2011, 2014, 2015, 2018, 2019, 2021, 2022)),
    ('US Open', 'hard', (2011, 2015, 2018, 2023)),
    ('Roland Garros', 'clay', (2016, 2021, 2023)),
  ),
  numbers=(
    (102, 'τίτλοι'),
    (428, 'εβδομάδες στο No. 1'),
    (8, 'χρονιές που έκλεισε No. 1'),
    (38, 'τελικοί Grand Slam'),
    (40, 'Masters 1000'),
    (1184, 'νίκες'),
    (7, 'ATP Finals'),
    (1, 'χρυσό ολυμπιακό μετάλλιο'),
  ),
  moments=(
    (2008, 'Το πρώτο', 'Μελβούρνη, στα 20 του.'),
    (
      2011,
      'Η χρονιά του',
      'Ξεκίνησε με 41 νίκες στη σειρά, πήρε τρία Grand Slam και έγινε No. 1.',
    ),
    (2016, 'Και τα τέσσερα', 'Με το Παρίσι κρατούσε και τα τέσσερα Grand Slam μαζί.'),
    (2023, 'Το εικοστό τέταρτο', 'Μελβούρνη, Παρίσι και Νέα Υόρκη σε μία χρονιά, στα 36 του.'),
    (2024, 'Το χρυσό', 'Ολυμπιακό χρυσό στο Παρίσι, στα 37. Ήταν το μόνο που του έλειπε.'),
    (2025, 'Στα μέρη μας', 'Ο 101ος τίτλος του ήρθε στην Αθήνα.'),
  ),
  learn='Τι μαθαίνουμε από τον Nole',
  lessons=(
    (
      'heart-pulse',
      'Δύο match point κάτω',
      'Τελικός του Wimbledon, 2019. Τα έσωσε και τα δύο, και τον πήρε.',
    ),
    (
      'flower1',
      'Τρώει γρασίδι',
      'Μια μπουκιά από το Centre Court όταν παίρνει το Wimbledon. Στο χώμα μην το δοκιμάσεις.',
    ),
    (
      'arrows-expand-vertical',
      'Σπαγγάτο στο σκληρό',
      'Και σηκώνεται. Εσύ κάνε πρώτα διατάσεις.',
    ),
    (
      'emoji-laughing',
      'Μιμείται τους πάντες',
      'Σερβίς, τικ, περπάτημα. Το γέλιο είναι μέσα στο παιχνίδι.',
    ),
  ),
  play='Αρκετά διάβασες. Βρες αντίπαλο και μην αφήσεις μπάλα να περάσει, σαν τον Nole.',
  note='Παίζει ακόμα. Οι αριθμοί είναι μέχρι το τέλος του {year}.',
  until=NOLE_UNTIL,
)

PLAYERS = (RAFA, ROGER, NOLE)
SLAM_TITLES = {one.key: sum(len(years) for _, _, years in one.slams) for one in PLAYERS}

# Fedal: Rafa's wins first, Roger's second.
FEDAL_SCORE = (24, 16)
FEDAL_SURFACES = (('Χώμα', 'clay', 14, 2), ('Σκληρό', 'hard', 9, 11), ('Γρασίδι', 'grass', 1, 3))
# Their Grand Slam finals: (year, tournament, surface, who won).
FEDAL_FINALS = (
  (2006, 'Roland Garros', 'clay', 'Rafa'),
  (2006, 'Wimbledon', 'grass', 'Roger'),
  (2007, 'Roland Garros', 'clay', 'Rafa'),
  (2007, 'Wimbledon', 'grass', 'Roger'),
  (2008, 'Roland Garros', 'clay', 'Rafa'),
  (2008, 'Wimbledon', 'grass', 'Rafa'),
  (2009, 'Australian Open', 'hard', 'Rafa'),
  (2011, 'Roland Garros', 'clay', 'Rafa'),
  (2017, 'Australian Open', 'hard', 'Roger'),
)

FEDAL = Legend(
  key='fedal',
  name='Fedal',
  look='fedal',
  kicker='Rafa και Roger',
  line='Δεκαπέντε χρόνια αντίπαλοι, φίλοι για πάντα.',
  shout=None,
  lang=None,
  photos=(
    Photo(
      'fedal-1.jpg',
      'Rafa και Roger στο Wimbledon, 2006',
      'Roger_Federer_and_Rafael_Nadal_at_the_2006_Wimbledon_Championships.jpg',
      'Georgio',
      'CC BY 2.0',
    ),
  ),
  slams=(),
  numbers=(
    (40, 'αγώνες'),
    (24, 'από αυτούς ήταν τελικοί'),
    (SLAM_TITLES['rafa'] + SLAM_TITLES['roger'], 'Grand Slam οι δυο τους'),
    (6, 'χρονιές σερί στο No. 1 και No. 2'),
  ),
  moments=(
    (2004, 'Η αρχή', 'Μαϊάμι. Ο Rafa, 17 χρονών, κερδίζει 6-3, 6-3 τον Roger, που ήταν No. 1.'),
    (
      2007,
      'Μισό χώμα, μισό γρασίδι',
      'Στη Μαγιόρκα έπαιξαν σε γήπεδο με άλλη επιφάνεια σε κάθε μεριά. Rafa, 12-10 στο τελευταίο tie break.',
    ),
    (
      2008,
      'Ο τελικός',
      'Wimbledon, 4 ώρες και 48 λεπτά, σχεδόν νύχτα. Rafa, 9-7 στο πέμπτο.',
    ),
    (
      2017,
      'Ξανά οι δυο τους',
      'Μελβούρνη, και οι δύο μετά από τραυματισμό. Roger, 6-3 στο πέμπτο.',
    ),
    (2020, 'Για καλό σκοπό', '51.954 άνθρωποι στο Κέιπ Τάουν, για τα παιδιά της Αφρικής.'),
    (
      2022,
      'Το αντίο',
      'Ο τελευταίος αγώνας του Roger ήταν διπλό με τον Rafa. Μετά έκλαιγαν χέρι χέρι στον πάγκο.',
    ),
  ),
  learn='Τι μαθαίνουμε από τους δύο',
  lessons=(
    ('graph-up-arrow', 'Ο αντίπαλος σε ανεβάζει', 'Κράτα κοντά αυτόν που σε κερδίζει.'),
    ('arrow-repeat', 'Πάντα υπάρχει ρεβάνς', 'Σαράντα φορές. Εσείς πού είστε;'),
    ('people', 'Μετά το φιλέ, φίλοι', 'Μέσα δεν χαρίζεις πόντο. Έξω κερνάς μπίρα.'),
  ),
  play='Κάθε Rafa θέλει τον Roger του. Βρες τον δικό σου.',
  note=None,
)

MAGNUS = Legend(
  key='magnus',
  name='Magnus Carlsen',
  look='night',
  kicker='Φαν του από τότε που ήταν 14',
  line='Ο αδιαμφισβήτητος GOAT.',
  shout='Sjakk matt!',
  lang='nb',
  photos=(
    Photo(
      'magnus-1.jpg',
      'Ο Magnus στο Wijk aan Zee, 2023',
      'Magnus_Carlsen_in_2023_(52638329349).jpg',
      'Frans Peeters',
      'CC BY-SA 2.0',
    ),
    Photo(
      'magnus-2.jpg',
      'Ο Magnus στην Ολυμπιάδα του Μπακού, 2016',
      'Carlsen_Magnus_(30238051906).jpg',
      'Andreas Kontokanis',
      'CC BY-SA 2.0',
    ),
  ),
  titles='{count} παγκόσμιοι τίτλοι',
  slams=(
    ('Blitz', 'blitz', (2009, 2014, 2017, 2018, 2019, 2022, 2023, 2024, 2025, 2026)),
    ('Rapid', 'rapid', (2014, 2015, 2019, 2022, 2023, 2025)),
    ('Κλασικό', 'classical', (2013, 2014, 2016, 2018, 2021)),
    ('Freestyle', 'freestyle', (2026,)),
  ),
  numbers=(
    ('2882', 'το ψηλότερο Elo του'),
    (125, 'κλασικές παρτίδες σερί χωρίς ήττα'),
    (15, 'χρόνια σερί στο No. 1'),
    (13, 'χρονών grandmaster'),
    (8, 'φορές πρώτος στο Wijk aan Zee'),
    (7, 'Norway Chess'),
    (5, 'χρονιές με rapid και blitz μαζί'),
    (1, 'Παγκόσμιο Κύπελλο'),
  ),
  games=(
    Game(
      'karjakin',
      'Το δώρο γενεθλίων',
      'Νέα Υόρκη, 2016',
      'Magnus Carlsen',
      'Sergey Karjakin',
      'w',
      """1. e4 c5 2. Nf3 d6 3. d4 cxd4 4. Nxd4 Nf6 5. f3 e5 6. Nb3 Be7 7. c4 a5
      8. Be3 a4 9. Nc1 O-O 10. Nc3 Qa5 11. Qd2 Na6 12. Be2 Nc5 13. O-O Bd7
      14. Rb1 Rfc8 15. b4 axb3 16. axb3 Qd8 17. Nd3 Ne6 18. Nb4 Bc6 19. Rfd1 h5
      20. Bf1 h4 21. Qf2 Nd7 22. g3 Ra3 23. Bh3 Rca8 24. Nc2 R3a6 25. Nb4 Ra5
      26. Nc2 b6 27. Rd2 Qc7 28. Rbd1 Bf8 29. gxh4 Nf4 30. Bxf4 exf4 31. Bxd7 Qxd7
      32. Nb4 Ra3 33. Nxc6 Qxc6 34. Nb5 Rxb3 35. Nd4 Qxc4 36. Nxb3 Qxb3 37. Qe2 Be7
      38. Kg2 Qe6 39. h5 Ra3 40. Rd3 Ra2 41. R3d2 Ra3 42. Rd3 Ra7 43. Rd5 Rc7
      44. Qd2 Qf6 45. Rf5 Qh4 46. Rc1 Ra7 47. Qxf4 Ra2+ 48. Kh1 Qf2 49. Rc8+ Kh7
      50. Qh6+""",
      {
        'start': 'Τελευταία παρτίδα rapid για τον παγκόσμιο τίτλο.',
        '48b': 'Ο μαύρος απειλεί ματ. Δεν θα προλάβει.',
        '50w': 'Χαρίζει τη βασίλισσα. Όπως και να την πάρεις, είναι ματ.',
      },
      '48b',
      ('50w',),
    ),
    Game(
      'ernst',
      'Στα 13 του',
      'Wijk aan Zee, 2004',
      'Magnus Carlsen',
      'Sipke Ernst',
      'w',
      """1. e4 c6 2. d4 d5 3. Nc3 dxe4 4. Nxe4 Bf5 5. Ng3 Bg6 6. h4 h6 7. Nf3 Nd7
      8. h5 Bh7 9. Bd3 Bxd3 10. Qxd3 e6 11. Bf4 Ngf6 12. O-O-O Be7 13. Ne4 Qa5
      14. Kb1 O-O 15. Nxf6+ Nxf6 16. Ne5 Rad8 17. Qe2 c5 18. Ng6 fxg6 19. Qxe6+ Kh8
      20. hxg6 Ng8 21. Bxh6 gxh6 22. Rxh6+ Nxh6 23. Qxe7 Nf7 24. gxf7 Kg7
      25. Rd3 Rd6 26. Rg3+ Rg6 27. Qe5+ Kxf7 28. Qf5+ Rf6 29. Qd7#""",
      {
        '18w': 'Αφήνει τον ίππο στο g6. Αν τον πάρεις, άνοιξες την πόρτα.',
        '21w': 'Τώρα και ο αξιωματικός.',
        '22w': 'Και ο πύργος. Ο βασιλιάς έμεινε μόνος.',
        '29w': 'Ματ.',
      },
      '18w',
      ('18w',),
    ),
  ),
  moments=(
    (2004, 'Grandmaster', 'Στα 13 του. Τον έλεγαν ήδη Μότσαρτ του σκακιού.'),
    (2013, 'Παγκόσμιος πρωταθλητής', 'Τσενάι, στα 22 του, χωρίς να χάσει παρτίδα.'),
    (2014, 'Και τα τρία μαζί', 'Κλασικό, rapid και blitz. Τον Μάιο το Elo του έφτασε το 2882.'),
    (2021, '136 κινήσεις', 'Μία παρτίδα στο Ντουμπάι, σχεδόν οκτώ ώρες. Την κέρδισε.'),
    (
      2023,
      'Άφησε το στέμμα',
      'Δεν είχε όρεξη για άλλο ματς. Το ίδιο καλοκαίρι πήρε το Παγκόσμιο Κύπελλο.',
    ),
    (
      2026,
      'Ο 22ος τίτλος',
      'Δύο μέσα στη χρονιά: το Freestyle, με τα κομμάτια ανακατεμένα, και το δέκατο blitz, στην Κωνσταντινούπολη.',
    ),
  ),
  learn='Τι μαθαίνουμε από τον Magnus',
  lessons=(
    (
      'hourglass-split',
      'Ισοπαλία; Όχι ακόμα',
      'Παίζει και τα ήσυχα φινάλε μέχρι να κουραστεί ο άλλος.',
    ),
    (
      'tag',
      'Το τζιν δεν αλλάζει',
      'Του είπαν να βάλει άλλο παντελόνι και έφυγε. Το τζιν πουλήθηκε 36.100 δολάρια, για καλό σκοπό.',
    ),
    (
      'trophy',
      'Ξέρει και από μπάλα',
      'Τον Δεκέμβριο του 2019 ήταν πρώτος στο Fantasy Premier League, ανάμεσα σε εκατομμύρια.',
    ),
    (
      'shuffle',
      'Παίζει ό,τι άνοιγμα να ’ναι',
      'Η παρτίδα κερδίζεται μετά. Μην κατηγορείς το άνοιγμα.',
    ),
  ),
  play='Αρκετά διάβασες. Βρες αντίπαλο και μην του δώσεις ισοπαλία, σαν τον Magnus.',
  note='Παίζει ακόμα. Οι αριθμοί είναι μέχρι το τέλος του {year}. Τον τίτλο blitz του 2024 τον μοιράστηκε, όπως και μερικές από τις πρωτιές του.',
  until=MAGNUS_UNTIL,
  golds=(
    (
      'Τα σοβαρά',
      'gold',
      (
        ('Wijk aan Zee', (2008, 2010, 2013, 2015, 2016, 2018, 2019, 2022)),
        ('Norway Chess', (2016, 2019, 2020, 2021, 2022, 2024, 2025)),
        ('London Chess Classic', (2009, 2010, 2012, 2015)),
        ('Shamkir', (2014, 2015, 2018, 2019)),
        ('Bilbao', (2011, 2012, 2016)),
        ('Παγκόσμιο Κύπελλο', (2023,)),
        ('Candidates', (2013,)),
        ('Sinquefield Cup', (2013, 2018)),
        ('Tal Memorial', (2011, 2012)),
        ('Pearl Spring', (2009, 2010)),
        ('Bazna Kings', (2010, 2011)),
        ('Biel', (2007, 2011)),
        ('Grenke', (2015, 2019)),
        ('Zagreb', (2019,)),
        ('Isle of Man', (2017,)),
        ('Qatar Masters', (2015,)),
        ('Zurich', (2014,)),
        ('Grand Prix Baku', (2008,)),
        ('Aerosvit', (2008,)),
        ('TePe Sigeman', (2026,)),
        ('Sarajevo', (2006,)),
        ('Πρωτάθλημα Νορβηγίας', (2006,)),
        ('Wijk aan Zee B', (2006,)),
        ('Gausdal', (2005,)),
        ('Wijk aan Zee C', (2004,)),
      ),
    ),
    (
      'Τα γρήγορα',
      'rapid',
      (
        ('Grand Chess Tour', (2015, 2017)),
        ('SuperUnited Croatia', (2022, 2023, 2025)),
        ('Superbet Poland', (2023, 2024)),
        ('Leuven', (2016, 2017)),
        ('Paris', (2017,)),
        ('Abidjan', (2019,)),
        ('Kolkata', (2019,)),
        ('Lindores Abbey', (2019,)),
        ('Clutch Champions Showdown', (2025,)),
        ('Tal Memorial Blitz', (2012,)),
        ('UNAM', (2012,)),
        ('Amber', (2010,)),
        ('Kristiansund', (2010,)),
        ('Glitnir Blitz', (2006,)),
      ),
    ),
    (
      'Side quests',
      'esports',
      (
        ('Esports World Cup', (2025, 2026)),
        ('Freestyle Tour', (2025,)),
        ('Freestyle Paris', (2025,)),
        ('Grenke Freestyle', (2025,)),
        ('Freestyle G.O.A.T. Challenge', (2024,)),
        ('Casablanca Chess', (2024,)),
        ('Speed Chess Championship', (2016, 2017, 2023, 2024, 2025)),
        ('Champions Chess Tour', (2021, 2022, 2023, 2024)),
        ('Magnus Carlsen Tour', (2020,)),
        ('Magnus Carlsen Invitational', (2020,)),
        ('Legends of Chess', (2020,)),
        ('Chessable Masters', (2020, 2024, 2025)),
        ('Julius Baer Generation Cup', (2022, 2023, 2024)),
        ('FTX Crypto Cup', (2021, 2022)),
        ('Airthings Masters', (2022, 2023)),
        ('Aimchess Rapid', (2021, 2023)),
        ('Charity Cup', (2022,)),
        ('New In Chess Classic', (2021,)),
        ('Chess.com Classic', (2025,)),
        ('Chess.com Open', (2026,)),
      ),
    ),
  ),
  trolling=Trolling(
    jokes=(
      (
        'incognito',
        'Με ψεύτικο όνομα',
        'Έμπαινε στο Lichess σαν DrNykterstein, άνοιγε με g4 και έπαιρνε κεφάλι.',
      ),
      (
        'emoji-laughing',
        'Ο βασιλιάς βγήκε βόλτα',
        'Σε επίσημο τουρνουά, με τον βασιλιά στη δεύτερη κίνηση. Ο Nakamura έσκασε στα γέλια και έκανε το ίδιο.',
      ),
    ),
    respect=(
      (
        'wifi-off',
        'Έδωσε πίσω τη νίκη',
        'Το 2020 έπεσε το internet του Ding σε ισόπαλη θέση και έχασε στον χρόνο. Στην επόμενη ο Magnus χάρισε τη βασίλισσα στην 4η κίνηση και εγκατέλειψε.',
      ),
      (
        'chat-quote',
        '«Τεράστιος σεβασμός»',
        'Έτσι το εξήγησε: σέβεται τον Ding και σαν παίχτη και σαν άνθρωπο, και αυτό ήταν το μόνο σωστό.',
      ),
    ),
    game=Game(
      'bongcloud',
      'Διπλό Bongcloud',
      'Online, 2021',
      'Magnus Carlsen',
      'Hikaru Nakamura',
      'w',
      '1. e4 e5 2. Ke2 Ke7 3. Ke1 Ke8 4. Ke2 Ke7 5. Ke1 Ke8 6. Ke2 Ke7',
      {
        '2w': 'Η χειρότερη δεύτερη κίνηση που υπάρχει. Επίτηδες.',
        '2b': 'Κι εκείνος το ίδιο. Οι σχολιαστές τα παίζουν.',
        '6b': 'Τρεις φορές η ίδια θέση, ισοπαλία. Είχαν περάσει και οι δύο ήδη.',
      },
      '2b',
      (),
      draw=True,
    ),
  ),
)

KASPAROV = Legend(
  key='kasparov',
  name='Garry Kasparov',
  look='red',
  kicker='Το αφεντικό',
  line='Έπαιζε για να κερδίσει, και με τα μαύρα.',
  shout='Shakh i mat!',
  lang='ru-Latn',
  photos=(
    Photo(
      'kasparov-1.jpg',
      'Ο Kasparov στη στέγη του World Trade Center, 1995',
      'Kasparov-10.jpg',
      'Owen Williams, The Kasparov Agency',
      'CC BY-SA 3.0',
    ),
    Photo(
      'kasparov-2.jpg',
      'Ο Kasparov με το στεφάνι του παγκόσμιου πρωταθλητή, Μόσχα 1985',
      'Kasparov-1.jpg',
      'Owen Williams, The Kasparov Agency',
      'CC BY-SA 3.0',
    ),
  ),
  titles='15 χρόνια παγκόσμιος πρωταθλητής',
  slams=(
    ('Ματς για τον τίτλο', 'crown', (1985, 1986, 1987, 1990, 1993, 1995)),
    ('Linares', 'classical', (1990, 1992, 1993, 1997, 1999, 2000, 2001, 2002, 2005)),
    ('Χρυσά σε Ολυμπιάδα', 'gold', (1980, 1982, 1986, 1988, 1992, 1994, 1996, 2002)),
    ('Wijk aan Zee', 'rapid', (1999, 2000, 2001)),
  ),
  numbers=(
    ('2851', 'το ψηλότερο Elo του'),
    (255, 'μήνες στο No. 1'),
    (15, 'τουρνουά σερί στην πρώτη θέση'),
    (10, 'σούπερ τουρνουά σερί, ως το 2002'),
    (11, 'Όσκαρ σκακιού'),
    (7, 'ατομικά χρυσά σε Ολυμπιάδα'),
    (17, 'χρονών grandmaster'),
    (22, 'χρονών παγκόσμιος πρωταθλητής'),
  ),
  games=(
    Game(
      'topalov',
      'Η αθάνατη',
      'Wijk aan Zee, 1999',
      'Garry Kasparov',
      'Veselin Topalov',
      'w',
      """1. e4 d6 2. d4 Nf6 3. Nc3 g6 4. Be3 Bg7 5. Qd2 c6 6. f3 b5 7. Nge2 Nbd7
      8. Bh6 Bxh6 9. Qxh6 Bb7 10. a3 e5 11. O-O-O Qe7 12. Kb1 a6 13. Nc1 O-O-O
      14. Nb3 exd4 15. Rxd4 c5 16. Rd1 Nb6 17. g3 Kb8 18. Na5 Ba8 19. Bh3 d5
      20. Qf4+ Ka7 21. Rhe1 d4 22. Nd5 Nbxd5 23. exd5 Qd6 24. Rxd4 cxd4
      25. Re7+ Kb6 26. Qxd4+ Kxa5 27. b4+ Ka4 28. Qc3 Qxd5 29. Ra7 Bb7
      30. Rxb7 Qc4 31. Qxf6 Kxa3 32. Qxa6+ Kxb4 33. c3+ Kxc3 34. Qa1+ Kd2
      35. Qb2+ Kd1 36. Bf1 Rd2 37. Rd7 Rxd7 38. Bxc4 bxc4 39. Qxh8 Rd3
      40. Qa8 c3 41. Qa4+ Ke1 42. f4 f5 43. Kc1 Rd2 44. Qa7""",
      {
        '24w': 'Πύργος για ένα πιόνι. Από εδώ αρχίζει το κυνήγι.',
        '25w': 'Και ο δεύτερος πύργος, μπροστά στη βασίλισσα.',
        '36w': 'Μια ήσυχη κίνηση, και ο μαύρος βασιλιάς είναι ήδη στο d1.',
        '44w': 'Ο μαύρος εγκαταλείπει. Ο βασιλιάς του περπάτησε από το b8 ως το e1.',
      },
      '24w',
      ('24w', '36w'),
    ),
    Game(
      'karpov',
      'Το χταπόδι',
      'Μόσχα, 1985',
      'Anatoly Karpov',
      'Garry Kasparov',
      'b',
      """1. e4 c5 2. Nf3 e6 3. d4 cxd4 4. Nxd4 Nc6 5. Nb5 d6 6. c4 Nf6 7. N1c3 a6
      8. Na3 d5 9. cxd5 exd5 10. exd5 Nb4 11. Be2 Bc5 12. O-O O-O 13. Bf3 Bf5
      14. Bg5 Re8 15. Qd2 b5 16. Rad1 Nd3 17. Nab1 h6 18. Bh4 b4 19. Na4 Bd6
      20. Bg3 Rc8 21. b3 g5 22. Bxd6 Qxd6 23. g3 Nd7 24. Bg2 Qf6 25. a3 a5
      26. axb4 axb4 27. Qa2 Bg6 28. d6 g4 29. Qd2 Kg7 30. f3 Qxd6 31. fxg4 Qd4+
      32. Kh1 Nf6 33. Rf4 Ne4 34. Qxd3 Nf2+ 35. Rxf2 Bxd3 36. Rfd2 Qe3
      37. Rxd3 Rc1 38. Nb2 Qf2 39. Nd2 Rxd1+ 40. Nxd1 Re1+""",
      {
        '8b': 'Χαρίζει ένα πιόνι από το άνοιγμα.',
        '16b': 'Ο ίππος κάθεται στο d3 και απλώνει τα πλοκάμια του. Κανείς δεν κουνιέται.',
        '34w': 'Για να τον διώξει, ο λευκός δίνει τη βασίλισσα.',
        '40b': 'Ο λευκός εγκαταλείπει. Λίγες εβδομάδες μετά ο Kasparov ήταν πρωταθλητής.',
      },
      '16b',
      ('16b',),
    ),
  ),
  moments=(
    (1985, 'Παγκόσμιος πρωταθλητής', 'Μόσχα, 9 Νοεμβρίου, στην τελευταία παρτίδα του ματς.'),
    (
      1987,
      'Μόνο νίκη',
      'Σεβίλλη. Έπρεπε να κερδίσει την 24η παρτίδα για να μείνει στον θρόνο. Την κέρδισε.',
    ),
    (1995, 'Πάνω από τη Νέα Υόρκη', 'Ματς για τον τίτλο στον 107ο όροφο του World Trade Center.'),
    (
      1996,
      'Άνθρωπος 4, μηχανή 2',
      'Έχασε την πρώτη από τον Deep Blue και γύρισε το ματς. Τον επόμενο χρόνο η μηχανή πήρε τη ρεβάνς.',
    ),
    (
      1999,
      'Ένας εναντίον όλων',
      'Πάνω από 50.000 άνθρωποι ψήφιζαν μαζί την κάθε κίνηση. Τους κέρδισε σε 62.',
    ),
    (2005, 'Το αντίο', 'Πήρε το Linares και σταμάτησε. Ήταν ακόμα No. 1.'),
  ),
  learn='Τι μαθαίνουμε από τον Kasparov',
  lessons=(
    (
      'smartwatch',
      'Το ρολόι στο τραπέζι',
      'Το έβγαζε στην αρχή. Όταν το ξαναφορούσε, ήξερες ότι τελείωσες.',
    ),
    (
      'lightning-charge',
      'Πρώτα η επίθεση',
      'Το κομμάτι που δίνεις είναι επένδυση. Έτσι να το λες κι εσύ, όταν το χάνεις.',
    ),
    (
      'house-check',
      'Η δουλειά γίνεται στο σπίτι',
      'Τα ανοίγματά του ήταν έτοιμα πριν κάτσει. Εσύ κάνε έστω προθέρμανση.',
    ),
    (
      'emoji-angry',
      'Τα έλεγε όλα με το πρόσωπο',
      'Μια γκριμάτσα και ήξερες πώς πάει η παρτίδα. Στο πόκερ θα τον θέλαμε.',
    ),
  ),
  play='Αρκετά διάβασες. Βρες αντίπαλο και κάνε επίθεση, σαν τον Kasparov.',
  note='Το ματς του 1987 έληξε 12-12 και κράτησε τον τίτλο.',
)

CHESS = (MAGNUS, KASPAROV)

CROSSOVER = Crossover(
  sides=(
    ('magnus', 'w', 'Η δουλειά μαζί του ήταν μια μοναδική εμπειρία.'),
    ('kasparov', 'b', 'Ένα από τα μεγαλύτερα φυσικά ταλέντα που έχω συναντήσει.'),
  ),
  moments=(
    (
      2004,
      'Ο πιτσιρικάς και το αφεντικό',
      'Ο Magnus είναι 13 και παίρνει ισοπαλία από το No. 1 του κόσμου. Στη δεύτερη παρτίδα ο Garry καθάρισε.',
    ),
    (
      2009,
      'Δάσκαλος και μαθητής',
      'Ο Garry τον παίρνει υπό την προστασία του, με δύο εβδομάδες προπόνηση το καλοκαίρι στην Κροατία.',
    ),
    (
      2010,
      'Ο στόχος βγήκε',
      'Πρωτοχρονιά και ο Magnus είναι No. 1, νωρίτερα από το πλάνο. Τον Μάρτιο συνεχίζει μόνος του, χωρίς παρεξηγήσεις.',
    ),
    (
      2012,
      'Ο μαθητής ανέβηκε ψηλότερα',
      'Στο Λονδίνο φτάνει το 2861. Το 2851 του Garry κρατούσε 13 χρόνια. Καλή δουλειά, δάσκαλε.',
    ),
    (
      2020,
      'Ξανά μαζί, 16 χρόνια μετά',
      'Online, με ανακατεμένα κομμάτια. Ο Magnus πίεζε, ο Garry ξεγλίστρησε. Πάλι ισοπαλία.',
    ),
  ),
  game=Game(
    'reykjavik',
    'Η πρώτη τους',
    'Ρέικιαβικ, 2004',
    'Magnus Carlsen',
    'Garry Kasparov',
    'w',
    """1. d4 d5 2. c4 c6 3. Nf3 Nf6 4. Nc3 e6 5. Bg5 Nbd7 6. e3 Qa5 7. Nd2 Bb4
    8. Qc2 O-O 9. Be2 e5 10. O-O exd4 11. Nb3 Qb6 12. exd4 dxc4 13. Bxc4 a5
    14. a4 Qc7 15. Rae1 h6 16. Bh4 Bd6 17. h3 Nb6 18. Bxf6 Nxc4 19. Ne4 Bh2+
    20. Kh1 Nd6 21. Kxh2 Nxe4+ 22. Be5 Nd6 23. Qc5 Rd8 24. d5 Qd7 25. Nd4 Nf5
    26. dxc6 bxc6 27. Nxc6 Re8 28. Rd1 Qe6 29. Rfe1 Bb7 30. Nd4 Nxd4 31. Qxd4 Qg6
    32. Qg4 Qxg4 33. hxg4 Bc6 34. b3 f6 35. Bc3 Rxe1 36. Rxe1 Bd5 37. Rb1 Kf7
    38. Kg3 Rb8 39. b4 axb4 40. Bxb4 Bc4 41. a5 Ba6 42. f3 Kg6 43. Kf4 h5
    44. gxh5+ Kxh5 45. Rh1+ Kg6 46. Bc5 Rb2 47. Kg3 Ra2 48. Bb6 Kf7 49. Rc1 g5
    50. Rc7+ Kg6 51. Rc6 Bf1 52. Bf2""",
    {
      'start': 'Λευκά ο 13χρονος, μαύρα το No. 1 του κόσμου.',
      '27w': 'Ένα πιόνι πάνω ο μικρός. Ο Garry δεν το διασκεδάζει.',
      '52w': 'Ισοπαλία. Κανείς δεν ξαναείπε «ποιος είναι ο μικρός;».',
    },
    '27w',
    (),
    draw=True,
  ),
  revenge=Game(
    'revenge',
    'Η απάντηση',
    'Ρέικιαβικ, 2004',
    'Garry Kasparov',
    'Magnus Carlsen',
    'w',
    """1. c4 Nf6 2. Nc3 g6 3. e4 d6 4. d4 Bg7 5. Nf3 O-O 6. Be2 e5 7. Be3 exd4
    8. Nxd4 c6 9. f3 Re8 10. Bf2 d5 11. exd5 cxd5 12. c5 Nc6 13. O-O Nh5 14. Qd2 Be5
    15. g3 Bh3 16. Rfe1 Ng7 17. Rad1 Rc8 18. Ndb5 a6 19. Nd6 Bxd6 20. cxd6 d4
    21. Ne4 Bf5 22. d7 Bxd7 23. Bxd4 Nxd4 24. Qxd4 Nf5 25. Qxd7 Qb6+ 26. Kh1 Red8
    27. Qa4 Rxd1 28. Qxd1 Qxb2 29. Qb1 Rc2 30. Qxb2 Rxb2 31. Bc4 Nd4 32. Re3""",
    {
      'start': 'Τώρα τα λευκά τα έχει ο Garry, και δεν ήρθε για ισοπαλία.',
      '25w': 'Ένας αξιωματικός δώρο. Μάθημα πρώτο.',
      '32w': 'Ο Magnus εγκαταλείπει. Πέντε χρόνια μετά θα είχαν το ίδιο τραπέζι για προπόνηση.',
    },
    '25w',
    (),
  ),
  line='Ο ένας έμαθε τον άλλον. Ποιος είναι ο καλύτερος; Και οι δύο.',
  numbers=(
    ('το ψηλότερο Elo του', '2882', '2851'),
    ('χρονών grandmaster', '13', '17'),
    ('χρονών παγκόσμιος πρωταθλητής', '22', '22'),
    ('φορές πρώτος στο Wijk aan Zee', '8', '3'),
  ),
  lessons=(
    (
      'mortarboard',
      'Βρες κάποιον καλύτερό σου',
      'Κάτσε απέναντί του, φάε τη δεύτερη παρτίδα και ρώτα τον μετά τι έκανες λάθος.',
    ),
    (
      'graph-up-arrow',
      'Ο καλός δάσκαλος χάνει το ρεκόρ του',
      'Από τον μαθητή του. Και είναι μέρος της δουλειάς.',
    ),
    (
      'arrow-repeat',
      'Η ρεβάνς δεν λήγει',
      'Δεκαέξι χρόνια μετά έπαιξαν ξανά. Εσύ από πότε έχεις να παίξεις με τον δικό σου;',
    ),
  ),
)

GUS = Legend(
  key='gus',
  name='Gus Hansen',
  look='felt',
  kicker='Ο αγαπημένος του πόκερ',
  line='The Great Dane. Παίζει ό,τι φύλλα του έρθουν.',
  shout='All in!',
  lang='en',
  photos=(
    Photo(
      'gus-1.jpg',
      'Ο Gus στο Λονδίνο, 2008',
      'Gus_Hansen_2008.jpg',
      'Nicolas Richoffer',
      'CC BY-SA 4.0',
    ),
  ),
  titles='{count} μεγάλοι τίτλοι',
  slams=(
    ('World Poker Tour', 'crown', (2002, 2003, 2004)),
    ('Βραχιόλια WSOP', 'gold', (2010, 2026)),
    ('Poker Superstars', 'rapid', (2005,)),
    ('Aussie Millions', 'freestyle', (2007,)),
    ('Poker Million', 'classical', (2010,)),
  ),
  numbers=(
    (28, 'χρονών στον πρώτο τίτλο'),
    (16, 'χρόνια από το ένα βραχιόλι στο άλλο'),
    (747, 'παίχτες στη Μελβούρνη, και κέρδισε'),
    (329, 'χέρια έπαιξε εκεί'),
    (1500000, 'δολάρια Αυστραλίας για την πρώτη θέση'),
    (575700, 'δολάρια σε ένα ποτ'),
    ('4%', 'να το πάρει, και το πήρε'),
    (61, 'η θέση του στο Main Event του 2007'),
  ),
  hand=Hand(
    'Το κρυφό καρέ',
    'High Stakes Poker, 2006',
    ('Gus Hansen', (('5', 'diamond'), ('5', 'club'))),
    ('Daniel Negreanu', (('6', 'spade'), ('6', 'heart'))),
    (('9', 'club'), ('6', 'diamond'), ('5', 'heart'), ('5', 'spade'), ('8', 'spade')),
    (
      (
        'Πριν το flop',
        0,
        11700,
        18,
        80,
        'Ο Gus ανοίγει στα 2.100 με πεντάρια. Ο Daniel ανεβάζει στα 5.000 με εξάρια. Ο Gus πληρώνει.',
      ),
      (
        'Flop',
        3,
        63700,
        4,
        94,
        'Τρία ίδια και οι δύο, αλλά του Daniel είναι πιο μεγάλα. Ο Gus δεν το ξέρει και ανεβάζει στα 26.000. Μόνο ένα φύλλο τον σώζει.',
      ),
      (
        'Turn',
        4,
        111700,
        98,
        2,
        'Αυτό το φύλλο. Καρέ του πέντε, και ο Daniel με φουλ νομίζει ότι κερδίζει.',
      ),
      (
        'River',
        5,
        575700,
        100,
        0,
        'Ο Daniel ποντάρει 65.000 και ο Gus τα βάζει όλα. Ο Daniel το σκέφτεται πάνω από ένα λεπτό και πληρώνει.',
      ),
    ),
    1,
  ),
  moments=(
    (
      2002,
      'Το πρώτο WPT που έγινε ποτέ',
      'Bellagio, Λας Βέγκας. Το World Poker Tour ξεκίνησε εκεί, και το πήρε αυτός.',
    ),
    (2004, 'Τρίτη χρονιά, τρίτο WPT', 'Μετά το Λας Βέγκας και το Λος Άντζελες, και η Καραϊβική.'),
    (
      2004,
      'Με δέκα-οκτώ',
      'Πλήρωσε all-in με 10♦ 8♦, γιατί με δεκάρι, είπε, δεν πάει πάσο. Απέναντι είχε εφτάρια. Στο flop ήρθε οχτάρι.',
    ),
    (
      2007,
      'Μελβούρνη, χέρι με χέρι',
      'Μετά από κάθε χέρι ηχογραφούσε τι σκέφτηκε. Κέρδισε το Aussie Millions και το έκανε βιβλίο.',
    ),
    (2010, 'Το βραχιόλι', 'Λονδίνο, ένας εναντίον ενός, στο WSOP Europe.'),
    (
      2026,
      'Και δεύτερο, στα 52',
      'Μπαχάμες, Δεκέμβριος, εννιά παιχνίδια σε ένα τουρνουά. «Το ένα είναι τύχη, τα δύο σύμπτωση», είπε.',
    ),
  ),
  learn='Τι μαθαίνουμε από τον Gus',
  lessons=(
    (
      'lightning-charge',
      'Πίεση, όλη την ώρα',
      'Επιτίθεσαι και μαζεύεις μάρκες. Οι άσοι μπορεί να μην έρθουν ποτέ.',
    ),
    (
      'eye',
      'Παίζεις τα φύλλα του άλλου',
      'Τα δικά σου τα ξέρεις ήδη. Κοίτα τι έχει αυτός, ή τι φοβάται.',
    ),
    (
      'calculator',
      'Τρέλα με μαθηματικά',
      'Μοιάζει με τρέλα, αλλά έχει κάνει τον λογαριασμό. Πριν το πόκερ ήταν κορυφαίος στο backgammon.',
    ),
    (
      'journal-text',
      'Πες και τα λάθη σου',
      'Στο βιβλίο του γράφει και τα χέρια που δεν έπαιξε καλά. Εσύ πες τουλάχιστον ένα.',
    ),
    (
      'heart',
      'Μικρός ήθελε να γίνει τενίστας',
      'Δεν του βγήκε, και τώρα έχει κολλήσει με το padel. Για ένα σετ τον περιμένουμε.',
    ),
  ),
  play='Αρκετά διάβασες. Κάτσε στο τραπέζι και μην περιμένεις άσους, σαν τον Gus.',
  note='Παίζει ακόμα. Οι αριθμοί είναι ως τον Δεκέμβριο του {year}.',
  until=GUS_UNTIL,
)

KIPCHOGE = Legend(
  key='kipchoge',
  name='Eliud Kipchoge',
  look='leaf',
  kicker='Ο φιλόσοφος του δρόμου',
  line='Κανένας άνθρωπος δεν έχει όρια.',
  shout='1:59:40',
  lang='en',
  photos=(
    Photo(
      'kipchoge-1.jpg',
      'Ο Eliud στο Βερολίνο, 2022',
      'Eliud_Kipchoge_in_Berlin.jpg',
      'Desitlicheresguruweil',
      'CC BY-SA 4.0',
    ),
    Photo(
      'kipchoge-2.jpg',
      'Τα τελευταία 200 μέτρα στη Βιέννη, 2019',
      'INEOS_159_Eliud_last_200m.jpg',
      'Triathlet 79',
      'CC BY-SA 4.0',
    ),
  ),
  titles='{count} νίκες σε μαραθώνιο',
  slams=(
    ('Βερολίνο', 'clay', (2015, 2017, 2018, 2022, 2023)),
    ('Λονδίνο', 'clay', (2015, 2016, 2018, 2019)),
    ('Ολυμπιακό χρυσό', 'gold', (2016, 2021)),
    ('Αμβούργο', 'clay', (2013,)),
    ('Ρότερνταμ', 'clay', (2014,)),
    ('Σικάγο', 'clay', (2014,)),
    ('Ένσχεντε', 'clay', (2021,)),
    ('Τόκιο', 'clay', (2022,)),
    ('Μελβούρνη', 'clay', (2026,)),
  ),
  numbers=(
    ('2:01:09', 'ο πιο γρήγορός του, στο Βερολίνο'),
    ('2:50', 'το κάθε χιλιόμετρο στη Βιέννη'),
    (10, 'νίκες στη σειρά'),
    (41, 'λαγοί στη Βιέννη'),
    (185, 'βήματα το λεπτό'),
    (22505, 'βήματα στο Βερολίνο του 2018'),
    (80, 'δευτερόλεπτα πιο μπροστά στους Ολυμπιακούς του 2021'),
    (3, 'χιλιόμετρα ως το σχολείο, τρέχοντας'),
  ),
  tree=Tree(
    'Είκοσι πέντε χρόνια σε 42,195 χιλιόμετρα',
    'Κάθε χιλιόμετρο είναι επτά μήνες και κάθε λουλούδι ένας μαραθώνιος που κέρδισε.',
    date(2001, 10, 11),
    date(2026, 10, 11),
    (
      (
        date(2001, 10, 11),
        'Ένας σπόρος',
        'Είναι 16 και ζητάει πρόγραμμα από τον γείτονα, που έχει ολυμπιακό μετάλλιο. Κάθε δύο εβδομάδες ξαναπάει για το επόμενο. Περνάνε μήνες ώσπου ο Patrick Sang να μάθει πώς τον λένε.',
      ),
      (
        date(2003, 8, 31),
        'Φύτρωσε',
        'Παρίσι, 5.000 μέτρα. Παγκόσμιος πρωταθλητής, και είναι 18.',
      ),
      (
        date(2004, 8, 28),
        'Πέρασε κι από εδώ',
        'Χάλκινο στους Ολυμπιακούς της Αθήνας. Όποιος ήταν στο ΟΑΚΑ τον είδε, και δεν ήξερε τι βλέπει.',
      ),
      (
        date(2008, 8, 23),
        'Ασημένιο',
        'Πεκίνο, πάλι στα 5.000. Το ολυμπιακό χρυσό θα αργήσει οχτώ χρόνια, και δεν θα είναι στον στίβο.',
      ),
      (
        date(2012, 9, 1),
        'Κλάδεμα',
        'Έβδομος στα προκριματικά της Κένυας, δεν πάει στους Ολυμπιακούς του Λονδίνου. Αφήνει τον στίβο και βγαίνει στον δρόμο.',
      ),
      (
        date(2013, 4, 21),
        'Το πρώτο λουλούδι',
        'Αμβούργο, ο πρώτος του μαραθώνιος. Τον κερδίζει, με ρεκόρ διαδρομής.',
      ),
      (
        date(2014, 4, 13),
        'Στα μισά του δρόμου',
        'Ρότερνταμ. Από εδώ αρχίζουν δέκα νίκες στη σειρά, μαζί και το χρυσό στο Ρίο.',
      ),
      (
        date(2017, 5, 6),
        '25 δευτερόλεπτα',
        'Μόντσα, στην πίστα της Formula 1, 2:00:25. Δεν λέει ότι δεν τα κατάφερε. Λέει ότι πια λείπουν 25 δευτερόλεπτα.',
      ),
      (
        date(2018, 9, 16),
        'Παγκόσμιο ρεκόρ',
        'Βερολίνο, 2:01:39. Το προηγούμενο το κατεβάζει 78 δευτερόλεπτα με τη μία.',
      ),
      (
        date(2019, 10, 12),
        'Εδώ οι άλλοι βρίσκουν τοίχο',
        'Βιέννη, 1:59:40. Κανείς δεν είχε τρέξει ποτέ μαραθώνιο κάτω από δύο ώρες. Στα τελευταία μέτρα οι λαγοί κάνουν στην άκρη, και εκείνος δείχνει τον κόσμο. Επίσημο ρεκόρ δεν είναι. Πρώτος είναι.',
      ),
      (
        date(2022, 9, 25),
        'Ακόμα ψηλώνει',
        'Βερολίνο, 2:01:09. Έναν χρόνο μετά το δεύτερο ολυμπιακό χρυσό, και στα 37 του, δεν έχει τρέξει ποτέ πιο γρήγορα.',
      ),
      (
        date(2024, 8, 10),
        'Πέφτουν και φύλλα',
        'Παρίσι, μετά το 30ό χιλιόμετρο. Σταματάει, περπατάει με τριακόσιους ανθρώπους δίπλα του, και τους χαρίζει τα παπούτσια, το νούμερο και τις κάλτσες του.',
      ),
      (
        date(2026, 10, 11),
        'Στα 41, πάλι πρώτος',
        'Μελβούρνη. Τρία χρόνια χωρίς νίκη, και να το δέκατο έβδομο λουλούδι. Χαίρεται, λέει, που τρέχει με τους Gen Z.',
      ),
    ),
    (
      date(2013, 4, 21),  # Hamburg
      date(2014, 4, 13),  # Rotterdam
      date(2014, 10, 12),  # Chicago
      date(2015, 4, 26),  # London
      date(2015, 9, 27),  # Berlin
      date(2016, 4, 24),  # London
      date(2016, 8, 21),  # the Olympics, in Rio
      date(2017, 9, 24),  # Berlin
      date(2018, 4, 22),  # London
      date(2018, 9, 16),  # Berlin
      date(2019, 4, 28),  # London
      date(2021, 4, 18),  # Enschede
      date(2021, 8, 8),  # the Olympics of Tokyo, in Sapporo
      date(2022, 3, 6),  # Tokyo
      date(2022, 9, 25),  # Berlin
      date(2023, 9, 24),  # Berlin
      date(2026, 10, 11),  # Melbourne
    ),
    (
      'Η καλύτερη στιγμή να φυτέψεις ένα δέντρο ήταν πριν από 25 χρόνια.',
      'Η δεύτερη καλύτερη είναι σήμερα.',
    ),
    'The best time to plant a tree was 25 years ago. The second-best time to plant a tree is today.',
    'Το είχε δει γραμμένο σε ένα σχολείο στον Καναδά, και το είπε στην Οξφόρδη.',
  ),
  pace=7180,
  moments=(),
  learn='Τι μαθαίνουμε από τον Eliud',
  lessons=(
    (
      'unlock',
      'Η πειθαρχία είναι ελευθερία',
      'Ελεύθεροι, λέει, είναι μόνο οι πειθαρχημένοι. Οι άλλοι κάνουν ό,τι τους πει η διάθεσή τους.',
    ),
    (
      'emoji-smile',
      'Όταν πονάει, χαμογελάει',
      'Επίτηδες, για να ξεχαστεί. Δοκίμασέ το στο επόμενο τάι μπρέικ.',
    ),
    (
      'journal-text',
      'Τα γράφει όλα',
      'Κάθε προπόνηση, σε τετράδιο. Ως το 2018 είχε γεμίσει δεκαπέντε.',
    ),
    (
      'bucket',
      'Καθαρίζει και την τουαλέτα',
      'Στο προπονητικό όλοι έχουν τη σειρά τους, και αυτός μαζί. Εσύ μάζεψε τουλάχιστον τις μπάλες.',
    ),
    (
      'tree',
      'Φυτεύει στ’ αλήθεια',
      'Έχει αναλάβει πενήντα εκτάρια δάσος. Αν κλείνεις τα 60, λέει, φύτεψε 60 δέντρα.',
    ),
    (
      'heart',
      'Τρώει πατάτες',
      'Με ugali και φασόλια. Το ξέραμε ότι είναι δικός μας.',
    ),
  ),
  play='Αρκετά διάβασες. Βάλε παπούτσια και βγες, έστω για ένα χιλιόμετρο.',
  note='Τρέχει ακόμα. Οι αριθμοί είναι ως τον Δεκέμβριο του {year}.',
  until=KIPCHOGE_UNTIL,
)

ALL = {one.key: one for one in (*PLAYERS, FEDAL, *CHESS, GUS, KIPCHOGE)}


def titles(legend):
  """How many the years on his page are, for the heading."""
  return sum(len(years) for _, _, years in legend.slams)


def road(tree, day):
  """How many kilometres of his marathon are behind him by that day."""
  return MARATHON * (day - tree.start).days / (tree.finish - tree.start).days


def blooms(tree):
  """Where on that road each of his flowers opens."""
  return [round(road(tree, day), 3) for day in tree.won]


def hundred(legend):
  """The seconds that a hundred metres take at his pace."""
  return legend.pace / (MARATHON * 10)


def cabinet(legend):
  """Everything he won, for the small medals at the end of his page: the slams
  and then the golds, each (group, look, ((event, years), ...)); empty for who
  has no golds."""
  if not legend.golds:
    return ()
  slams = tuple((name, years) for name, _, years in legend.slams)
  return (('Τα παγκόσμια', 'crown', slams), *legend.golds)


def crossover(legend):
  """The game of the two seen from his side of the board, or None."""
  for key, colour, _ in CROSSOVER.sides:
    if key == legend.key:
      return CROSSOVER.game._replace(side=colour)
  return None


def all_games():
  """Every game with a board, for Stockfish."""
  games = [game for legend in CHESS for game in legend.games]
  return [
    *games,
    *(one.trolling.game for one in CHESS if one.trolling),
    CROSSOVER.game,
    CROSSOVER.revenge,
  ]


def medals(legend):
  return sum(len(years) for _, _, events in cabinet(legend) for _, years in events)


@functools.cache
def evals():
  try:
    with open(EVALS_PATH, encoding='utf-8') as data:
      return json.load(data)
  except OSError:
    return {}


def sans(game):
  """The moves of a game, without their numbers."""
  return [word for word in game.moves.split() if not word[0].isdigit()]


@functools.cache
def replay(game):
  """Every position of a game, the start first: a list of
  board: 64 characters, his side of the board at the bottom ('.' is empty),
  moved: the squares of the last move, as places in board,
  move: that move, such as '24. Rxd4' or '16... Nd3',
  text: what to say about it, in Greek ('' for most),
  good: whether it gets a !!,
  check: the square of a king in check, or None,
  fell: the square of the loser's king once it's over, or None (a draw too),
  white, score: the evaluation bar (chess_club.eval_bar)."""
  flip = 7 if game.side == 'b' else 56  # python-chess starts from a1
  board = chess.Board()
  moves = sans(game)
  scores = evals().get(game.key, [])
  won = '1/2-1/2' if game.draw else '1-0' if game.side == 'w' else '0-1'
  loser = chess.BLACK if game.side == 'w' else chess.WHITE
  positions = []

  def add(moved=(), name='', label=''):
    pieces = ['.'] * 64
    for square, piece in board.piece_map().items():
      pieces[square ^ flip] = piece.symbol()
    at = len(positions)
    score = chess_club.eval_bar(scores[at] if at < len(scores) else None, won)
    positions.append(
      {
        'board': ''.join(pieces),
        'moved': [square ^ flip for square in moved],
        'move': label,
        'text': game.said.get(name, ''),
        'good': name in game.brilliant,
        'check': board.king(board.turn) ^ flip if board.is_check() else None,
        'fell': board.king(loser) ^ flip if at == len(moves) and not game.draw else None,
        'white': score and score['white'],
        'score': score and score['text'],
      }
    )

  add(name='start')
  for san in moves:
    white, number = board.turn, board.fullmove_number
    move = board.push_san(san)
    add(
      (move.from_square, move.to_square),
      '%d%s' % (number, 'w' if white else 'b'),
      '%d%s %s' % (number, '.' if white else '...', san),
    )
  return positions


def shown(game):
  """The position the board opens at."""
  number, side = int(game.shown[:-1]), game.shown[-1]
  return number * 2 - (side == 'w')
