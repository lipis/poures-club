"""Rafael Nadal, the tribute page (/nadal/): his career in plain data.

Lipis, 2026-12-22: "in our hearts nadal is the goat", with no mention of his
rivals and no comparisons. So everything here is his own: no opponents, no
"most ever", no records measured against somebody else.

The numbers are the final ones, from rolandgarros.com and atptour.com.
"""

# (tournament, look, the years he won it). The look is the surface's colour.
SLAMS = (
  (
    'Roland Garros',
    'clay',
    (2005, 2006, 2007, 2008, 2010, 2011, 2012, 2013, 2014, 2017, 2018, 2019, 2020, 2022),
  ),
  ('US Open', 'hard', (2010, 2013, 2017, 2019)),
  ('Wimbledon', 'grass', (2008, 2010)),
  ('Australian Open', 'hard', (2009, 2022)),
)
SLAM_TITLES = sum(len(years) for _, _, years in SLAMS)
PARIS_TITLES = len(SLAMS[0][2])

# (number, what it counts), the Greek is translated on the page.
NUMBERS = (
  (92, 'τίτλοι'),
  (63, 'τίτλοι στο χώμα'),
  (81, 'σερί νίκες στο χώμα'),
  (209, 'εβδομάδες στο No. 1'),
  (912, 'εβδομάδες σερί στο Top 10'),
  (1080, 'νίκες'),
  (5, 'Davis Cup με την Ισπανία'),
  (2, 'χρυσά ολυμπιακά μετάλλια'),
)

MOMENTS = (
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
)

LESSONS = (
  ('fire', 'Κάθε πόντος μετράει', 'Στο 0-40 ή στο match point, το ίδιο τρέξιμο.'),
  ('heart', '1.250 ρακέτες', 'Δεν έσπασε ούτε μία. Να το θυμάσαι μετά το επόμενο διπλό σου.'),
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
)
