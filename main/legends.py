"""Hidden tributes to the legends: /rafa/, /roger/, /nole/ and /fedal/.

Lipis, 2026-12-22: "in our hearts nadal is the goat", "for nole of course the
undisputed goat", and "all hidden": no page links here and search engines
don't list them. Whoever knows the address finds them.

A player's page is his own story: his rivals are not named and nothing is a
comparison or a "most ever". Fedal is the one page about two of them.

The Greek texts are translated on the page. The numbers come from
rolandgarros.com, atptour.com, usopen.org and Wikipedia. Rafa and Roger have
retired; Nole hasn't, so his are as of NOLE_UNTIL and need a look every year.
"""

import collections

NOLE_UNTIL = 2026

# file in static/img/legends, what it shows, its page on Wikimedia Commons,
# the photographer and the licence (both must stay on the page).
Photo = collections.namedtuple('Photo', 'file alt page author licence')

# look: the colours of the page. shout: the big word, in the language lang.
# slams: (tournament, surface, the years he won it), the most won first.
# numbers: (number, what it counts). moments: (year, heading, text).
# lessons: (icon, heading, text), under the heading learn.
Legend = collections.namedtuple(
  'Legend',
  'key name look kicker line shout lang photos slams numbers moments learn lessons play note',
)

LICENCES = {
  'CC BY 2.0': 'https://creativecommons.org/licenses/by/2.0/',
  'CC BY-SA 2.0': 'https://creativecommons.org/licenses/by-sa/2.0/',
}

RAFA = Legend(
  key='rafa',
  name='Rafa Nadal',
  look='clay',
  kicker='Στην καρδιά μας',
  line='Για τους Πουρέδες ο GOAT είναι ένας.',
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
      'Δεν έσπασε ούτε μία. Να το θυμάσαι μετά το επόμενο διπλό σου.',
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

ALL = {one.key: one for one in (*PLAYERS, FEDAL)}
