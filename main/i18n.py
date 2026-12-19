# coding: utf-8
"""Two languages, Greek (the source text) and English.

Templates and views write the Greek text inside _() and the English comes
from EN below. A string with no English entry is shown in Greek, so a missing
translation never breaks a page. The language comes from the `lang` cookie
(set by the flags in the header, /lang/<code>/), else Greek.
"""

import flask

LANGUAGES = ('el', 'en')
DEFAULT = 'el'
COOKIE = 'lang'

MONTHS = {
  'el': ['Ιανουαρίου', 'Φεβρουαρίου', 'Μαρτίου', 'Απριλίου', 'Μαΐου', 'Ιουνίου',
         'Ιουλίου', 'Αυγούστου', 'Σεπτεμβρίου', 'Οκτωβρίου', 'Νοεμβρίου', 'Δεκεμβρίου'],
  'en': ['January', 'February', 'March', 'April', 'May', 'June', 'July',
         'August', 'September', 'October', 'November', 'December'],
}
MONTHS_SHORT = {
  'el': ['Ιαν', 'Φεβ', 'Μαρ', 'Απρ', 'Μάι', 'Ιουν', 'Ιουλ', 'Αυγ', 'Σεπ', 'Οκτ', 'Νοε', 'Δεκ'],
  'en': ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec'],
}


def _user_lang():
  try:
    import auth
    user_db = auth.current_user_db()
  except Exception:
    return None
  lang = getattr(user_db, 'lang', None) if user_db and user_db.key else None
  return lang if lang in LANGUAGES else None


def get_lang():
  if not flask.has_request_context():
    return DEFAULT
  lang = getattr(flask.g, 'lang', None)
  if lang:
    return lang
  lang = flask.request.cookies.get(COOKIE)
  if lang not in LANGUAGES:
    # No cookie (new device): the language saved on their profile.
    lang = _user_lang() or DEFAULT
  flask.g.lang = lang
  return lang


def months_short():
  return MONTHS_SHORT[get_lang()]


def gettext(text, **kwargs):
  if get_lang() == 'en':
    text = EN.get(text, text)
  return text.format(**kwargs) if kwargs else text


def plural(count, one, many):
  """plural(3, 'νίκη', 'νίκες') -> 'νίκες' (or 'wins')."""
  return gettext(one if abs(count or 0) == 1 else many)


def format_date(value, style='long'):
  """long: 20 Μαΐου 2026 / 20 May 2026; short: 20 Μάι 26 / 20 May 26."""
  if not value:
    return ''
  lang = get_lang()
  if style == 'short':
    return '%d %s %s' % (value.day, MONTHS_SHORT[lang][value.month - 1], value.strftime('%y'))
  return '%d %s %d' % (value.day, MONTHS[lang][value.month - 1], value.year)


SEPARATORS = {
  # (thousands, decimal), as in CLDR: 1.504,5 in Greek, 1,504.5 in English.
  'el': ('.', ','),
  'en': (',', '.'),
}


def format_number(value, decimals=0):
  """Number in the current language: 1.504 / 21,4 in Greek, 1,504 / 21.4
  in English. Rounds like '%.Nf' and never shows -0."""
  if value is None or value == '':
    return ''
  text = '%.*f' % (decimals, value)
  if float(text) == 0:
    text = text.lstrip('-')
  sign = '-' if text.startswith('-') else ''
  whole, _, frac = text.lstrip('-').partition('.')
  thousands, decimal = SEPARATORS[get_lang()]
  groups = []
  while len(whole) > 3:
    groups.insert(0, whole[-3:])
    whole = whole[:-3]
  groups.insert(0, whole)
  return sign + thousands.join(groups) + (decimal + frac if frac else '')


EN = {
  # Navigation and menus
  'Βαθμολογία': 'Ranking',
  'Εξέλιξη': 'Progress',
  'Γήπεδα': 'Courts',
  'Κανόνες': 'Rules',
  'Είσοδος': 'Sign in',
  'Έξοδος': 'Sign out',
  'Προφιλ': 'Profile',
  'Γλώσσα': 'Language',

  # Homepage
  'Γεια σου, {name}': 'Hi, {name}',
  'θέση': 'place',
  'σερί νίκες': 'wins in a row',
  'σερί ήττες': 'losses in a row',
  'έπαιξες σήμερα': 'played today',
  'έπαιξες χθες': 'played yesterday',
  'τελ. ματς πριν {days} μέρες': 'last match {days} days ago',
  'Καταγραφή αγώνα': 'Log a match',
  'Αγώνες': 'Matches',
  'Όλοι': 'All',
  'Δες όλους τους αγώνες': 'See all matches',
  'Καλώς ήρθες στο': 'Welcome to',
  'Δεν υπάρχουν ακόμα αγώνες για βαθμολογία.': 'There are no matches yet to rank anyone.',

  # Ranking
  'Όνομα': 'Name',
  'Ανενεργοί': 'Inactive',
  'νίκη': 'win',
  'νίκες': 'wins',
  'ήττα': 'loss',
  'ήττες': 'losses',

  'Σερί': 'Streak',
  'Ν': 'W',
  'Η': 'L',
  'Διαφ.': 'Gap',
  'Νέος': 'New',
  'Ανέβηκε {n}': 'Up {n}',
  'Έπεσε {n}': 'Down {n}',
  'Αλλαγή θέσης': 'Position change',
  'Αλλαγή θέσης τις τελευταίες 30 μέρες': 'Position change in the last 30 days',

  'Τουρνουά': 'Tournament',
  '{n} παίχτες': '{n} players',
  'Νικητής ημέρας': 'Winner of the day',

  # Matches
  'Επεξεργασία': 'Edit',
  'Χώμα': 'Clay',
  'Σκληρό': 'Hard',
  'Γρασίδι': 'Grass',
  'Κανένα γήπεδο με αυτά τα φίλτρα.': 'No courts match these filters.',
  'Επί πληρωμή': 'Paid',
  'Δωρεάν': 'Free',
  'Δεν ξέρω': "Don't know",
  'Χρέωση': 'Fee',

  # Log a match
  'Πότε;': 'When?',
  'Σήμερα': 'Today',
  'Χθες': 'Yesterday',
  'Νωρίτερα': 'Earlier',
  'Προηγούμενος μήνας': 'Previous month',
  'Επόμενος μήνας': 'Next month',
  'Παίχτης 1': 'Player 1',
  'Παίχτης 2': 'Player 2',
  'Όλοι…': 'Everyone…',
  'Σετ': 'Sets',
  'Λιγότερα': 'Fewer',
  'Περισσότερα': 'More',
  'Επιφάνεια': 'Surface',
  'Σχόλιο (προαιρετικό)': 'Comment (optional)',
  'Διάλεξε δύο παίχτες': 'Pick two players',
  'Αποθήκευση': 'Save',
  'Διαγραφή': 'Delete',
  'Σίγουρα θες να το διαγράψεις;': 'Are you sure you want to delete it?',
  'Νέος αγώνας': 'New match',
  'Δεν γίνεται μελλοντική ημερομηνία': "The date can't be in the future",
  'Διάλεξε διαφορετικό παίχτη': 'Pick a different player',
  'Δεν γίνεται 0 - 0': "It can't be 0 - 0",
  'Ο αγώνας καταγράφηκε. Η βαθμολογία ενημερώνεται σε λίγα δευτερόλεπτα.':
    'Match logged. The ranking updates in a few seconds.',
  'Το ματς διαγράφτηκε.': 'The match was deleted.',
  'Μόνο οι παίχτες του αγώνα μπορούν να τον αλλάξουν.':
    'Only the players of a match can change it.',
  'Ο αγώνας είναι παλιός. Μίλα με κάποιον admin για να τον αλλάξεις.':
    'This match is old. Ask an admin to change it.',
  'Οι πρόσφατοι αγώνες σου': 'Your recent matches',
  'Μπορείς να τους διορθώσεις μόνο τη μέρα του αγώνα':
    'You can fix them on the match day only',
  'Μπορείς να τους διορθώσεις για {days} μέρες από τον αγώνα':
    'You can fix them for {days} days from the match',

  # Player page
  'Κατάταξη': 'Rank',
  'Νικες (σετ)': 'Sets won',
  'Ήττες (σετ)': 'Sets lost',
  'Σερί ματς': 'Streak',
  'Τελ. μάτς': 'Last match',
  '({days} ημέρες πριν)': '({days} days ago)',
  'Πρόσφατη πορεία': 'Recent form',
  'Το Elo του {name} δίπλα στους πιο κοντινούς στη βαθμολογία.':
    "{name}'s Elo next to the players ranked closest to them.",
  '1 μήνας': '1 month',
  '3 μήνες': '3 months',
  '6 μήνες': '6 months',
  '1 χρόνος': '1 year',
  '2 χρόνια': '2 years',
  'Όλα': 'All',
  'Αποτελέσματα': 'Results',
  'Αποτέλεσμα': 'Result',
  'Σκορ': 'Score',
  'Αντίπαλος': 'Opponent',
  'Ημερομηνία': 'Date',
  'Νίκη': 'Win',
  'Ήττα': 'Loss',
  'Ισοπαλία': 'Draw',
  'Δες': 'View',
  'Περίοδος': 'Period',

  # Achievements
  'Διακρίσεις': 'Achievements',
  'Αγώνες': 'Matches',
  'Ν·Ι·Η': 'W·D·L',
  'Καλύτερο σερί': 'Best streak',
  'Ψηλότερο Elo': 'Peak Elo',
  'Συχνότερος αντίπαλος ({n})': 'Top rival ({n})',
  'Καμία διάκριση ακόμα. Ώρα για τένις!': 'No achievements yet. Time for some tennis!',
  'No. {place} του {year}': 'No. {place} of {year}',
  'Τέλος χρονιάς': 'Year end',
  'No. 1 τώρα': 'No. 1 now',
  'Πρώην No. 1': 'Former No. 1',
  '{n} μέρες στην κορυφή': '{n} days at the top',
  'Ρεκόρ σερί νικών': 'Longest winning streak',
  '1 αγώνας': '1 match',
  'Δεν έχουν παίξει ακόμα': 'Not played yet',
  'Πιθανότητα για το επόμενο σετ': 'Chance to win the next set',
  'Το επόμενο σετ': 'The next set',
  '{name} κερδίζει': '{name} wins',
  '{n} νίκες στη σειρά': '{n} wins in a row',
  'Ψηλότερο Elo όλων': 'Highest Elo ever',
  '{n} Elo': '{n} Elo',
  'Οι περισσότερες νίκες': 'Most wins',
  '{n} νίκες': '{n} wins',
  'Οι περισσότεροι αγώνες': 'Most matches',
  '{n} αγώνες': '{n} matches',
  'Η καλύτερη μέρα': 'Best day',
  '+{n} Elo σε μία μέρα': '+{n} Elo in one day',
  'Η μεγαλύτερη έκπληξη': 'Biggest upset',
  'Νίκη απέναντι σε {n} Elo πάνω': 'Beat someone {n} Elo higher',
  'Οι περισσότερες ήττες': 'Most losses',
  '{n} ήττες': '{n} losses',
  'Το μεγαλύτερο σερί ηττών': 'Longest losing streak',
  '{n} ήττες στη σειρά': '{n} losses in a row',
  '{n}+ αγώνες': '{n}+ matches',
  '{n}+ νίκες': '{n}+ wins',
  'Ορόσημο': 'Milestone',

  # Progress page
  'Εξέλιξη Elo': 'Elo progress',
  'Η βαθμολογία κάθε παίχτη στο τέλος κάθε μέρας που έπαιξε. Πέρνα το ποντίκι ή το δάχτυλο πάνω από το γράφημα για λεπτομέρειες.':
    'Each player\'s rating at the end of every day they played. Hover or drag a finger over the chart for details.',
  'Πίνακας': 'Table',
  'Παίχτης': 'Player',
  'Elo τώρα': 'Elo now',
  'Ψηλότερο': 'Highest',
  'Χαμηλότερο': 'Lowest',
  'Μέρες αγώνων': 'Match days',
  'ανενεργός': 'inactive',
  'Εξέλιξη Elo ανά παίχτη': 'Elo progress per player',

  # Courts
  'Γήπεδο': 'Court',
  'Τηλ': 'Phone',
  'Χάρτης': 'Map',
  'Διόρθωση': 'Edit',
  'Βαλε νέο γήπεδο': 'Add a new court',
  'Δεν υπάρχουν γήπεδα.': 'There are no courts.',
  'Ρώτα τον admin για να βάλει μερικά.': 'Ask an admin to add some.',
  'Προσθήκη γηπέδου': 'Add court',
  'Νέο γήπεδο': 'New court',
  'Γήπεδο διαγράφτηκε.': 'The court was deleted.',
  'Τηλέφωνο': 'Phone',
  'Σχόλια': 'Comments',
  'Διεύθυνση': 'Address',
  'Σύνδεσμος Google Maps': 'Google Maps link',
  'Συντεταγμένες': 'Coordinates',
  'Σύνδεσμος κράτησης': 'Booking link',
  'Οδός και περιοχή, π.χ. Κωνσταντινουπόλεως 12, Πυλαία.': 'Street and area, e.g. Konstantinoupoleos 12, Pylaia.',
  'Η σελίδα ή η εφαρμογή όπου κλείνεις γήπεδο, αν υπάρχει.': 'The page or app where you book a court, if there is one.',
  'Άνοιξε το γήπεδο στο Google Maps, πάτα Κοινοποίηση και επικόλλησε εδώ τον σύνδεσμο.':
    'Open the court in Google Maps, tap Share and paste the link here.',
  'Πλάτος, μήκος, π.χ. 40.5872, 22.9881. Στο Google Maps, πάτα παρατεταμένα πάνω στο γήπεδο και αντέγραψε τους αριθμούς. Χρειάζονται για ακριβείς οδηγίες και για την απόσταση.':
    'Latitude, longitude, e.g. 40.5872, 22.9881. In Google Maps, long-press on the court and copy the numbers. They give exact directions and the distance.',
  'Γράψε πλάτος και μήκος, π.χ. 40.5872, 22.9881': 'Enter latitude and longitude, e.g. 40.5872, 22.9881',
  'Πόσα γήπεδα έχει από κάθε επιφάνεια': 'How many courts of each surface',
  'Τα γήπεδα όπου παίζει το {brand}: οδηγίες, τηλέφωνα και επιφάνειες.': 'The courts where {brand} plays: directions, phones and surfaces.',
  'γήπεδο': 'court',
  'γήπεδα': 'courts',
  'Κοντινότερα': 'Nearest',
  'Δες το στον χάρτη': 'See it on the map',
  'Οδηγίες': 'Directions',
  'Κράτηση': 'Book',

  # Rules page (headings; the rule texts have their own English version)
  'Στο γήπεδο': 'On court',
  'Πώς παίζουμε': 'How we play',
  'Καταγραφή': 'Logging',
  'Μετά το τελευταίο σετ': 'After the last set',
  'Πώς κινείται το Elo': 'How Elo moves',
  'Δωράκια': 'Perks',
  'Ποιος πληρώνει το γήπεδο': 'Who pays for the court',
  'Συμμετοχή': 'Joining',
  'Θες να παίξεις;': 'Want to play?',
  'Τένις': 'Tennis',
  'Τους κανόνες του τένις τους ξέρουμε. Εδώ είναι μόνο όσα ισχύουν ειδικά για εμάς.':
    'We all know the rules of tennis. These are only the ones that are specific to us.',
  'Γήπεδο ': 'Court ',
  'Διαφορά Elo': 'Elo gap',
  'Το φαβορί κερδίζει το σετ': 'Favourite wins the set',
  'Το φαβορί χάνει το σετ': 'Favourite loses the set',
  'ίδιο Elo': 'same Elo',

  '(προαιρετικό)': '(optional)',
  'Νικες (σετ)': 'Sets won',

  # History page
  'Ιστορία': 'History',
  'Από το {year}': 'Since {year}',
  'Η ιστορία μας': 'Our story',
  'Οι Poures είναι μια παρέα από τη Θεσσαλονίκη που παίζει μαζί από το 2002. Το τένις είναι το πιο καινούριο μας club.':
    'Poures is a group of friends from Thessaloniki who have played together since 2002. Tennis is our newest club.',
  'Πώς ξεκίνησαν όλα': 'How it all started',
  'Θεσσαλονίκη, καλοκαίρι 2002. Όλα ξεκίνησαν στο Dec, ένα internet café στη Ναυαρίνου, μέσα στον πυρετό της κυκλοφορίας του Warcraft III. Ήταν όλη η παρέα εκεί, για ένα-δυο μέρες χωρίς διακοπή.':
    'Thessaloniki, summer 2002. It all started at Dec, an internet café on Navarinou, in the middle of the Warcraft III launch hype. The whole crew was there, for a couple of days straight.',
  'Από τότε παίζουμε μαζί ό,τι παίζεται. Για τα πρώτα χρόνια δεν κρατούσαμε σκορ, οπότε αυτά ζουν στις ιστορίες μας.':
    'Since then we play together whatever there is to play. We kept no score in the early years, so those live on in our stories.',
  'Οι ιδρυτές': 'The founders',
  'Η ιστορία τους έρχεται σύντομα.': 'Their story is coming soon.',
  'Σύντομα': 'Coming soon',
  'Τα club μας': 'Our clubs',
  'Πόκερ': 'Poker',
  'Μαραθώνιος': 'Marathon',
  'Ποδήλατο': 'Cycling',
  'Σκάκι': 'Chess',
  'Με μπάλα': 'Ball games',
  'Αντοχή': 'Endurance',
  'Παιχνίδια μυαλού': 'Mind games',
  'Τα πάντα': 'Everything',
  'Ό,τι παίζεται, από το 2002': 'Whatever there is to play, since 2002',
  'Στο chess.com από το 2012': 'On chess.com since 2012',
  'Οι Poures στο σκάκι: {n} παρτίδες μεταξύ μας στο chess.com από το {year}, σε έναν πίνακα.':
    'Poures at chess: {n} games between us on chess.com since {year}, in one table.',
  'Από το {year} παίζουμε σκάκι μεταξύ μας στο chess.com, κυρίως παρτίδες με μία κίνηση τη μέρα.':
    'Since {year} we play chess against each other on chess.com, mostly daily games with one move a day.',
  'παρτίδες': 'games',
  'Σύνολο': 'Total',
  'Νίκες–ήττες του παίχτη της γραμμής απέναντι στον παίχτη της στήλης. ½ είναι οι ισοπαλίες, που μετράνε μισή νίκη στο ποσοστό.':
    'Wins–losses of the row player against the column player. ½ are the draws, which count as half a win in the score.',
  'Μέχρι την παρτίδα της {date}.': 'Up to the game of {date}.',
  'Όλες οι παρτίδες σε PGN': 'All games as PGN',
  'Τα προφίλ μας στο chess.com': 'Our chess.com profiles',
  'Λύπης': 'Lipis',
  'Σταύρος': 'Stavros',
  'Κώστας': 'Kostas',
  'Χρήστος': 'Christos',
  'Γιάννης': 'Ioannis',
  'Στέφανος': 'Stefanos',
  'Ευρωπαϊκά τουρνουά και home games': 'European tournaments and home games',
  'Από το 2021, με βαθμολογία Elo': 'Since 2021, with an Elo ranking',

  # Profile tags
  'Ιδρυτής': 'Founder',
  'Ιδρυτής των Πουρών': 'Poures founder',
  '{n} χρόνια': '{n} years',
  'Ένας από την παρέα που τα ξεκίνησε όλα στο Dec, στη Ναυαρίνου, όταν μόλις είχε βγει το Warcraft III.': 'One of the crew that started it all at Dec on Navarinou, when Warcraft III had just come out.',
  'Αποσυρμένος': 'Retired',
  'Δεν είναι πια στην κατάταξη. Οι αγώνες του μένουν στην ιστορία.': 'Not on the ranking any more. Their matches stay in the history.',
  'Διάλεξε το τένις αν θες να μπεις στην κατάταξη.': 'Pick tennis if you want to join the ranking.',
  'Αυτή η διεύθυνση είναι σελίδα του site. Διάλεξε άλλη.': 'That address is a page of the site. Pick another one.',
  'Τα club σου': 'Your clubs',
  'Διάλεξε όσα παίζεις με την παρέα.': 'Pick the ones you play with the crew.',
  'Το τένις μπαίνει μόνο του, αφού είσαι στην κατάταξη.': 'Tennis is added for you, since you are on the ranking.',
  'Από τον Μάρτιο του 2021 κρατάμε κάθε αγώνα τένις, με βαθμολογία Elo.':
    'Since March 2021 we keep every tennis match, with an Elo ranking.',
  'αγώνες': 'matches',
  'σετ': 'sets',
  'μέρες τένις': 'days of tennis',
  'μέρες': 'days',
  'τουρνουά': 'tournaments',
  'παίχτες': 'players',
  'Ρεκόρ': 'Records',
  'Το {year} μέχρι σήμερα': '{year} so far',
  'Η χρονιά του {year}': 'The year {year}',
  'Βαθμολογία στο τέλος της χρονιάς': 'Ranking at the end of the year',
  'Βαθμολογία μέχρι σήμερα': 'Ranking so far',
  'Μεγαλύτερο σερί': 'Longest streak',
  '{n} Elo κάτω': '{n} Elo behind',
  'Ο μεγαλύτερος αγώνας': 'Longest match',
  'Ανοίγει το poures.club και ο πρώτος πίνακας βαθμολογίας.': 'poures.club opens with the first ranking table.',
  'Η πρώτη μέρα με βαθμολογία': 'The first ranked day',
  'Ο πρώτος αγώνας': 'The first match',
  'Πρώτος αγώνας για': 'First match for',
  'Ο αγώνας No. {n} του club': 'The club\'s match No. {n}',
  'περνάει τον': 'passes',
  'και γίνεται No. 1': 'and becomes No. 1',
  'είναι το πρώτο No. 1': 'is the first No. 1',
  'Ρεκόρ όλων των εποχών': 'All-time records',
  'Η μεγαλύτερη κόντρα': 'Biggest rivalry',
  'Όλοι οι αγώνες': 'All matches',
  'Μέρες στο No. 1': 'Days at No. 1',
  'Η πιο γεμάτη μέρα': 'Busiest day',
  'Η πιο γεμάτη χρονιά': 'Busiest year',

  # Empty homepage
  'Το No. 1 είναι ελεύθερο': 'No. 1 is up for grabs',
  'Η βαθμολογία ξεκινάει με τον πρώτο αγώνα. Όποιος κερδίσει πρώτος, κάθεται πρώτος στον θρόνο.': 'The ranking starts with the first match. Win it and the throne is yours, for now.',
  'Κανένας αγώνας ακόμα': 'No matches yet',
  'Τα γήπεδα περιμένουν. Ο πρώτος αγώνας θα εμφανιστεί εδώ.': 'The courts are waiting. The first match will show up here.',

  # Footer
  'φτιαγμένο με': 'made with',
  'αγάπη': 'love',
  'από': 'by',
  'Θέλεις το ίδιο για τη δική σου παρέα;': 'Want the same for your own crew?',
  'Στείλε στον': 'Ping',
  'από τα γνωστά κανάλια, κάπως θα τον βρεις.': 'through the usual channels, you\'ll find a way.',

  # Install as an app
  'Εγκατάσταση εφαρμογής': 'Install the app',
  '{brand} στην οθόνη σου': '{brand} on your home screen',
  'Βαθμολογία και αγώνες με ένα πάτημα, σε πλήρη οθόνη, σαν κανονική εφαρμογή.': 'Rankings and matches in one tap, full screen, like a regular app.',
  'Εγκατάσταση': 'Install',
  'Κλείσιμο': 'Close',
  'Πάτα': 'Tap',
  'Κοινοποίηση': 'Share',
  'στη γραμμή του browser': 'in the browser toolbar',
  'Επίλεξε': 'Choose',
  'Προσθήκη στην οθόνη Αφετηρίας': 'Add to Home Screen',
  'Προσθήκη': 'Add',
  'πάνω δεξιά': 'at the top right',
  'Από το μενού του browser επίλεξε': 'From the browser menu choose',
  'ή': 'or',
  'Προσθήκη στην αρχική οθόνη': 'Add to Home screen',

  # Rules: line calls
  'Αποφάσεις': 'Calls',
  'Αποφάσεις στις γραμμές': 'Line calls',
  'Χωρίς διαιτητή, με τίμιο παιχνίδι': 'No umpire, fair play',
  # Player page stats
  'Κλήση': 'Call',
  'Διάλεξε παίχτη': 'Pick a player',
  'Αλλαγή': 'Change',
  'Παίχτες': 'Players',
  'Διάλεξε τον Παίχτη 1': 'Pick player 1',
  'Διάλεξε τον αντίπαλο': 'Pick the opponent',
  'Γνωστός ως': 'Known as',
  'από {n} παίκτες': 'of {n} players',
  'βαθμοί': 'points',
  'κερδισμένα': 'won',
  'Φόρμα': 'Form',
  'νίκη στη σειρά': 'win in a row',
  'νίκες στη σειρά': 'wins in a row',
  'ήττα στη σειρά': 'loss in a row',
  'ήττες στη σειρά': 'losses in a row',
  'Τελευταίο ματς': 'Last match',
  '{days} μέρες': '{days} days ago',

  # Install as an app: /app/ page, sheet, toasts, manifest
  '{brand} στο κινητό σου': '{brand} on your phone',
  'Δεν χρειάζεται App Store ούτε Play Store. Η σελίδα μπαίνει στην αρχική οθόνη σαν κανονική εφαρμογή.': 'No App Store or Play Store needed. The site goes on your home screen like a regular app.',
  'Την έχεις ήδη εγκατεστημένη.': 'You already have it installed.',
  'Εικονίδιο στην αρχική οθόνη, ανοίγει με ένα πάτημα': 'An icon on your home screen, one tap to open',
  'Πλήρης οθόνη, χωρίς τη γραμμή του browser': 'Full screen, without the browser bar',
  'Πιο γρήγορο, με συντομεύσεις για νέο αγώνα και βαθμολογία': 'Faster, with shortcuts to a new match and the ranking',
  'Ενημερώνεται μόνο του, πάντα η τελευταία έκδοση': 'Updates itself, always the latest version',
  'Η συσκευή σου': 'Your device',
  'Άνοιξε το {url} στο Safari (ή στο Chrome).': 'Open {url} in Safari (or Chrome).',
  'Safari: στη γραμμή κάτω ή πάνω. Chrome: πάνω δεξιά, δίπλα στη διεύθυνση.': 'Safari: in the bar at the bottom or top. Chrome: top right, next to the address.',
  'Αν δεν φαίνεται, σύρε τη λίστα προς τα κάτω.': "If you don't see it, scroll the list down.",
  'Έτοιμο!': 'Done!',
  'Άνοιξε το {url} στο Chrome.': 'Open {url} in Chrome.',
  'στο μήνυμα που εμφανίζεται, ή στο κουμπί παραπάνω.': 'in the message that appears, or the button above.',
  'Αλλιώς: μενού': 'Otherwise: menu',
  'Υπολογιστής': 'Computer',
  'Chrome ή Edge: πάτα το εικονίδιο εγκατάστασης στη γραμμή διεύθυνσης, ή το κουμπί παραπάνω.': 'Chrome or Edge: click the install icon in the address bar, or the button above.',
  'Safari σε Mac: μενού': 'Safari on a Mac: menu',
  'Αρχείο': 'File',
  'Προσθήκη στο Dock': 'Add to Dock',
  'Στείλε το {link} σε όποιον θέλει να το βάλει στο κινητό του.': 'Send {link} to anyone who wants it on their phone.',
  'στη γραμμή του Safari, κάτω ή πάνω': 'in the Safari bar, at the bottom or top',
  'πάνω δεξιά, δίπλα στη διεύθυνση': 'top right, next to the address',
  'στο μενού ☰ κάτω δεξιά': 'in the ☰ menu at the bottom right',
  'Είσαι μέσα σε άλλη εφαρμογή. Άνοιξε τη σελίδα στο': "You're inside another app. Open the page in",
  'και κάνε την εγκατάσταση από εκεί.': 'and install it from there.',
  'Αντιγράφηκε ✓': 'Copied ✓',
  'Αντιγραφή συνδέσμου': 'Copy link',
  'Έτοιμο! Θα το βρεις στην αρχική οθόνη σου.': "Done! You'll find it on your home screen.",
  'Όλοι οι τρόποι εγκατάστασης': 'All the ways to install',
  'Το {brand} εγκαταστάθηκε 🎾': '{brand} is installed 🎾',
  'Εφαρμογή': 'App',
  'Βαθμολογία Elo, αγώνες και κανόνες του Poures Club.': 'Elo ranking, matches and rules of Poures Club.',
  'Αγώνας': 'Match',
  'Βάλε το {brand} στην οθόνη του κινητού σου: iPhone, Android και υπολογιστής.': 'Put {brand} on your phone: iPhone, Android and computer.',
  # Header and account menu
  'Μενού': 'Menu',
  'Ο λογαριασμός μου': 'My account',
  'Η σελίδα μου': 'My page',
  'Ρυθμίσεις προφίλ': 'Profile settings',
  # Profile and profile edit
  'Το προφίλ μου': 'My profile',
  'Διόρθωση προφίλ': 'Edit profile',
  'Κωδικός πρόσβασης': 'Password',
  'Ό,τι αλλάζεις φαίνεται αμέσως στην κάρτα σου.': 'Your card updates as you type.',
  'Δημόσια σελίδα': 'Public page',
  'Χωρίς δική σου φωτογραφία, έρχεται από το Gravatar, με το email σου.': 'Without your own photo, it comes from Gravatar, using your email.',
  'Ανέβασε φωτογραφία': 'Upload photo',
  'Βάλε τη φωτογραφία σου': 'Add your photo',
  'Θα φαίνεται στην κατάταξη, στους αγώνες και στις κάρτες που στέλνεις στην παρέα.': 'It shows up in the ranking, on your matches and on the cards you send the gang.',
  'Αργότερα': 'Later',
  'Άλλαξε φωτογραφία': 'Change photo',
  'Αφαίρεση': 'Remove',
  'Διάλεξε το κάδρο': 'Frame your photo',
  'Σύρε για να το μετακινήσεις, μεγέθυνε με τα δάχτυλα ή τη μπάρα.': 'Drag to move it, pinch or use the slider to zoom.',
  'Μεγέθυνση': 'Zoom',
  'Η φωτογραφία άλλαξε.': 'Photo updated.',
  'Η φωτογραφία αφαιρέθηκε.': 'Photo removed.',
  'Αυτό δεν άνοιξε σαν φωτογραφία. Δοκίμασε ένα JPG ή PNG.': "That didn't open as a photo. Try a JPG or PNG.",
  'Τα στοιχεία σου': 'Your details',
  'Παρατσούκλι': 'Nickname',
  'Διεύθυνση σελίδας': 'Page address',
  'Επιβεβαιωμένο': 'Verified',
  'Χωρίς επιβεβαίωση': 'Not verified',
  'Δεν έχεις βάλει email': 'No email yet',
  'Πρόσθεσε τηλέφωνο για να σε βρίσκουν οι άλλοι παίκτες': 'Add a phone so other players can reach you',
  'Αλλαγή κωδικού': 'Change password',
  'Ορισμός κωδικού': 'Set password',
  'Πώς σε βλέπουν': 'How others see you',
  'Επικοινωνία': 'Contact',
  'Η σελίδα σου': 'Your page',
  'Ακύρωση': 'Cancel',
  'Κρυφό. Αν το αλλάξεις, θα σου έρθει email επιβεβαίωσης.': "Hidden. Change it and we'll send a confirmation email.",
  'Αποθηκεύτηκε.': 'Saved.',
  'Στην κατάταξη και στους αγώνες.': 'In the ranking and matches.',
  'Στη σελίδα σου.': 'On your page.',
  'Μόνο για συνδεδεμένους παίκτες.': 'Only signed-in players see it.',
  'Γενέθλια': 'Birthday',
  'Κρυφό. Μόνο για τη λέσχη, δεν φαίνεται πουθενά.': 'Hidden. Only for the club, never shown anywhere.',
  'Έλεγξε την ημερομηνία.': 'Check the date.',
  'Μικρά λατινικά γράμματα, αριθμοί και τελείες.': 'Lowercase letters, numbers and dots.',
  'Μόνο μικρά λατινικά γράμματα, αριθμοί και τελείες.': 'Only lowercase letters, numbers and dots.',
  'Αυτό το email το έχει ήδη άλλος λογαριασμός.': 'Another account already uses this email.',
  'Αυτή η διεύθυνση είναι πιασμένη.': 'This address is taken.',
  # Head-to-head highlights
  'Στιγμές': 'Highlights',
  'Τρέχον σερί': 'Current streak',
  '1 νίκη': '1 win',
  'στον τελευταίο αγώνα': 'in the last match',
  'Πρώτος αγώνας': 'First match',
  'Τελευταίος αγώνας': 'Last match',
  'Τελευταίοι {n} αγώνες': 'Last {n} matches',
  'Σύγκριση': 'Comparison',
  'Μεγαλύτερο σερί νικών': 'Longest winning streak',
  'Μεγαλύτερη νίκη': 'Biggest win',
  'Ανά χρονιά': 'By year',
  'Αντιστροφή': 'Swap',
  'Αγώνες που κέρδισε': 'Matches won',
  'Ισοπαλίες': 'Draws',
  'Σετ που κέρδισε': 'Sets won',
  'Elo από τον άλλον': 'Elo from each other',
  # Link previews (titles, descriptions, share images)
  '{name} στο {brand}, το τένις κλαμπ με βαθμολογία Elo.': '{name} at {brand}, the tennis club with an Elo ranking.',
  '{name} στο {brand}: #{rank} στην κατάταξη, Elo {elo}, σετ {won}-{lost}.': '{name} at {brand}: #{rank} in the ranking, Elo {elo}, sets {won}-{lost}.',
  'Σερί {n} νικών.': '{n} wins in a row.',
  'Τελευταίος αγώνας: {date}.': 'Last match: {date}.',
  '{name} · #{rank} στο {brand}': '{name} · #{rank} at {brand}',
  'Η κάρτα του {name}: θέση, Elo, σετ και τελευταίοι αγώνες.': 'Card of {name}: rank, Elo, sets and recent matches.',
  '{a} και {b} πρόσωπο με πρόσωπο: σετ και πιθανότητες για το επόμενο σετ.': '{a} and {b} face to face: sets and the odds for the next set.',
  '{a} εναντίον {b} στο {brand}: {w1}-{w2} σε σετ, σε {matches}. Τελευταίος αγώνας: {date}.': '{a} vs {b} at {brand}: {w1}-{w2} in sets, in {matches}. Last match: {date}.',
  '{a} εναντίον {b} στο {brand}: δεν έχουν παίξει ακόμα μεταξύ τους.': "{a} vs {b} at {brand}: they haven't played each other yet.",
  'Επόμενο σετ: {a} {p1}%, {b} {p2}%.': 'Next set: {a} {p1}%, {b} {p2}%.',
  '1 αγώνα': '1 match',
  '{title}, σε {surface} στις {date}. Elo: {a} {d1}, {b} {d2}.': '{title}, on {surface} on {date}. Elo: {a} {d1}, {b} {d2}.',
  'Η ιστορία του {brand}: οι Πουρέδες από το 2002, οι κλαμπ τους και τα χρόνια του τένις με ρεκόρ και No. 1.': 'The story of {brand}: the Poures since 2002, their clubs and the tennis years with records and No. 1s.',
  '{brand}: βαθμολογία Elo στο τένις': '{brand}: tennis Elo ranking',
  'Η βαθμολογία Elo, οι τελευταίοι αγώνες και οι μονομαχίες του {brand}, του τένις κλαμπ για φίλους.': 'The Elo ranking, latest matches and head-to-heads of {brand}, the tennis club for friends.',
  'Πώς παίζεται το {brand}: αγώνες, σετ, Elo και κατάταξη.': 'How {brand} works: matches, sets, Elo and ranking.',
  'Η εξέλιξη του Elo κάθε παίκτη του {brand} στον χρόνο.': "Every {brand} player's Elo over time.",
  # Match page
  'Μεταξύ τους': 'Between them',
  'Αγώνας {n} από {total}': 'Match {n} of {total}',
  'Ο πρώτος τους αγώνας': 'Their first match',
  'Ο σύνδεσμος αντιγράφηκε': 'Link copied',
  'Την ίδια μέρα': 'Same day',
  'Καταγραφή: {name}': 'Logged by {name}',
  # Year in review
  'Ανασκόπηση {year}': '{year} in review',
  'Ανασκόπηση χρονιάς': 'Year in review',
  'Η χρονιά μας στο τένις: βραβεία, μονομαχίες και η χρονιά κάθε παίχτη.': 'Our year in tennis: awards, rivalries and every player\'s year.',
  'Το {year} στο {brand}: {matches} αγώνες, {sets} σετ, {players} παίχτες. Πρώτος στο Elo: {name}.': '{year} at {brand}: {matches} matches, {sets} sets, {players} players. Top of the Elo: {name}.',
  'νέοι παίχτες': 'new players',
  'Η χρονιά σου': 'Your year',
  'Η χρονιά δεν έχει τελειώσει ακόμα: η σελίδα αλλάζει με κάθε νέο αγώνα.': 'The year isn\'t over yet: this page updates with every new match.',
  'Αγώνες ανά μήνα': 'Matches per month',
  'μ.ο. {n}': 'avg {n}',
  'Τα βραβεία της χρονιάς': 'Awards of the year',
  'Πρωταθλητής της χρονιάς': 'Player of the year',
  'Elo {elo} μέχρι σήμερα': 'Elo {elo} so far',
  'Elo {elo} στο τέλος της χρονιάς': 'Elo {elo} at the end of the year',
  'Ο πύραυλος': 'Rocket',
  '+{n} Elo μέσα στη χρονιά': '+{n} Elo over the year',
  'Σιδερένιος': 'Iron man',
  'Ασταμάτητος': 'Unstoppable',
  '{n} νίκες στη σειρά': '{n} wins in a row',
  'Φονιάς γιγάντων': 'Giant killer',
  'Η μέρα της χρονιάς': 'Day of the year',
  '+{n} Elo σε μία μέρα': '+{n} Elo in one day',
  '{n} σετ σε έναν αγώνα': '{n} sets in one match',
  'Κοινωνικός': 'Social butterfly',
  '{n} διαφορετικοί αντίπαλοι': '{n} different opponents',
  'Η πιο γεμάτη μέρα': 'Busiest day',
  'Οι μονομαχίες της χρονιάς': 'Rivalries of the year',
  'Η χρονιά κάθε παίχτη': 'Every player\'s year',
  'Πρώτη χρονιά': 'First year',
  'Καλύτερη νίκη': 'Best win',
  'Καλύτερο σερί': 'Best streak',
  'Καλύτερη μέρα': 'Best day',
  'Αντίπαλος της χρονιάς': 'Most played',
  'Ψηλότερο Elo': 'Highest Elo',
  'ποσοστό νικών': 'win rate',
  'Άλλες χρονιές': 'Other years',
  # What's new
  'Τι νέο': "What's new",
  'Τι καινούριο έχει το {brand}: φωτογραφίες, σελίδες αγώνων, κάρτες για share, head-to-head, γήπεδα και άλλα.': "What's new in {brand}: photos, match pages, share cards, head-to-head, courts and more.",
  'Δεκέμβριος 2026': 'December 2026',
  'Πολλά καινούρια πράγματα για να δοκιμάσεις στο {brand}. Αυτά είναι τα αγαπημένα μας.': 'Lots of new things to try in {brand}. These are our favourites.',
  'Η χρονιά σου στο τένις': 'Your year in tennis',
  'Η καλύτερη νίκη, το μεγαλύτερο σερί και το μεγαλύτερο άλμα Elo κάθε παίκτη.': "Every player's best win, longest streak and biggest Elo jump.",
  'Φωτογραφία προφίλ': 'Profile photo',
  'Ανέβασε τη φωτογραφία σου και κόψ’ την όπως θέλεις. Φαίνεται στη βαθμολογία, στους αγώνες και στις κάρτες.': 'Upload your photo and crop it just how you like. It shows up in the ranking, on matches and on share cards.',
  'Μια σελίδα για κάθε αγώνα': 'A page for every match',
  'Σκορ, Elo, πόσες φορές έχετε παίξει μεταξύ σας και οι άλλοι αγώνες της ίδιας μέρας. Πάτα το σκορ σε οποιονδήποτε αγώνα.': 'Score, Elo, how many times you have played each other and the other matches that day. Tap the score on any match.',
  'Δες τον τελευταίο αγώνα': 'See the latest match',
  'Κάρτες για share': 'Share cards',
  'Στείλε έναν παίκτη, έναν αγώνα ή ένα head-to-head στο WhatsApp ή στο Viber και εμφανίζεται κάρτα με φωτογραφίες και σκορ.': 'Send a player, a match or a head-to-head on WhatsApp or Viber and a card with photos and scores shows up.',
  'Δοκίμασε με μια σελίδα παίκτη': 'Try it with a player page',
  'Head-to-head': 'Head-to-head',
  'Highlights, σερί, φόρμα, σύγκριση και ανά χρονιά για κάθε ζευγάρι παικτών.': 'Highlights, streaks, form, comparison and year by year for every pair of players.',
  'Δες ένα head-to-head': 'See a head-to-head',
  'Οδηγίες, τηλέφωνο και κράτηση για κάθε γήπεδο, φίλτρα για επιφάνεια και για δωρεάν ή με πληρωμή, και το πιο κοντινό πρώτο.': 'Directions, phone and booking for every court, filters for surface and free or paid, and the nearest one first.',
  'Βρες γήπεδο': 'Find a court',
  'Διόρθωσε τον αγώνα σου': 'Fix your match',
  'Έβαλες λάθος σκορ; Μπορείς να διορθώσεις ή να σβήσεις τον αγώνα σου για {n} μέρες από τον αγώνα. Μετά, μόνο ο admin.': 'Entered the wrong score? You can fix or delete your match for {n} days from the match. After that, only the admin can.',
  'Πιο γρήγορες σελίδες': 'Faster pages',
  'Η βαθμολογία, η εξέλιξη, η ιστορία και οι σελίδες των παικτών ανοίγουν πολύ πιο γρήγορα.': 'The ranking, progress, history and player pages open much faster.',
  'Εφαρμογή στο κινητό': 'An app on your phone',
  'Βάλε το {brand} στην αρχική οθόνη του κινητού σου και άνοιξέ το σαν εφαρμογή.': 'Add {brand} to your home screen and open it like an app.',
  'Διάβασε την ιστορία': 'Read the story',

  # Sign in
  'Μπες για να καταγράφεις αγώνες και να βλέπεις το Elo σου.': 'Sign in to log your matches and follow your Elo.',
  'Συνέχεια με {brand}': 'Continue with {brand}',
  'Να με θυμάσαι σε αυτή τη συσκευή': 'Keep me signed in on this device',
  'Δεν δημοσιεύουμε τίποτα για λογαριασμό σου.': 'We never post anything on your behalf.',
  'Είσαι ήδη μέσα': "You're already in",
  'Έχεις συνδεθεί ως {name}. Για να μπεις με άλλο λογαριασμό, αποσυνδέσου πρώτα.': "You're signed in as {name}. To use another account, sign out first.",
  'Στην αρχική': 'Go home',
  'Νέος λογαριασμός': 'New account',
  'Ξέχασες τον κωδικό;': 'Forgot password?',
  'Έχεις ήδη λογαριασμό;': 'Already have an account?',
  'Εγγραφή': 'Sign up',
  # Player page of someone with no matches yet
  'Καλώς ήρθες στους Πουρές!': 'Welcome to Poures!',
  'Δεν έχεις αγώνες ακόμα. Μέχρι τότε, ρίξε μια ματιά στο κλαμπ.': 'No matches yet. Until then, have a look around the club.',
  '{name} δεν έχει αγώνες ακόμα': '{name} has no matches yet',
  'Μέχρι τότε, ρίξε μια ματιά στο κλαμπ.': 'Until then, have a look around the club.',
  'Ποιος είναι πρώτος τώρα και οι τελευταίοι αγώνες.': "Who's on top right now and the latest matches.",
  'Το Elo όλων μέρα με τη μέρα.': "Everyone's Elo, day by day.",
  'Οι Πουρές από το 2002 και τα ρεκόρ του κλαμπ.': 'Poures since 2002 and the club records.',
  'Πού παίζουμε, με οδηγίες και κρατήσεις.': 'Where we play, with directions and booking.',
  'Πώς μετράνε οι αγώνες και οι βαθμοί.': 'How matches and points are counted.',
  'Διάλεξε δύο παίκτες και δες ποιος κερδίζει.': 'Pick two players and see who wins.',
  # All-time records page.
  'Elo κάτω': 'Elo below',
  '{w} νίκες σε {n} αγώνες': '{w} wins in {n} matches',
  'Ένας παίχτης, μία μέρα': 'One player, one day',
  'Ένας παίχτης, μία χρονιά': 'One player, one year',
  'Ήττες στη σειρά': 'Losses in a row',
  'Όλα τα ρεκόρ του club σε μία σελίδα, με βάθρο για το καθένα. Αλλάζουν με κάθε νέο αγώνα.': 'Every club record on one page, each with its podium. They change with every new match.',
  'Όλα τα ρεκόρ του {brand}: No. 1, σερί, εκπλήξεις, κόντρες και οι πιο γεμάτες μέρες, με βάθρο για το καθένα.': 'Every {brand} record: No. 1, streaks, upsets, rivalries and the busiest days, each with its podium.',
  'Όλες μαζί, από την πρώτη μέρα του πίνακα': 'All together, since the ranking began',
  'Από την πρώτη μέρα': 'Since day one',
  'Από το internet café του 2002 μέχρι σήμερα, χρονιά με τη χρονιά.': 'From the 2002 internet café to today, year by year.',
  'Δεν υπάρχουν ακόμα αγώνες.': 'No matches yet.',
  'Δες τα ρεκόρ': 'See the records',
  'Η παλιά έκδοση': 'The old version',
  'Εκεί μαζεύαμε τους αγώνες μας από το 2021. Τώρα επιτέλους τους δείχνουμε όπως τους θέλαμε. Η παλιά μένει για ανάμνηση, μόνο για ανάγνωση, και παγώνει στις 31 Δεκεμβρίου 2026.': 'That\'s where we collected our matches since 2021. Now we finally show them the way we wanted. The old one stays as a keepsake, read-only, and freezes on 31 December 2026.',
  'Δες την παλιά έκδοση': 'See the old version',
  'Διαφορετικοί αντίπαλοι': 'Different opponents',
  'Η μεγαλύτερη θητεία στο No. 1': 'Longest reign at No. 1',
  'Η πιο ισορροπημένη κόντρα': 'Closest rivalry',
  'Η πιο μονόπλευρη κόντρα': 'Most one-sided rivalry',
  'Η χειρότερη μέρα': 'Worst day',
  'Κάποιος έπρεπε να χάσει': 'Someone had to lose',
  'Κόντρες': 'Rivalries',
  'Μέρες με τουλάχιστον έναν αγώνα': 'Days with at least one match',
  'Μέρες χωρίς κανέναν αγώνα': 'Days without a single match',
  'Με τουλάχιστον {n} αγώνες': 'At least {n} matches',
  'Νίκες στη σειρά': 'Wins in a row',
  'Νίκες χωρίς χαμένο σετ': 'Wins without dropping a set',
  'Νίκη απέναντι σε πολύ ψηλότερο Elo': 'A win against a much higher Elo',
  'Ο αγώνας που έφερε τους περισσότερους πόντους': 'The match worth the most points',
  'Ο αντίπαλος δεν πήρε ούτε ένα': 'The opponent did not win a single one',
  'Ο πιο γεμάτος μήνας': 'Busiest month',
  'Οι περισσότερες μέρες στο γήπεδο': 'Most days on court',
  'Οι περισσότεροι αγώνες ανάμεσα σε δύο': 'Most matches between two players',
  'Οι περισσότεροι αγώνες σε έναν μήνα': 'Most matches in one month',
  'Οι περισσότεροι αγώνες σε μία μέρα': 'Most matches in one day',
  'Οι περισσότεροι αγώνες σε μία χρονιά': 'Most matches in one year',
  'Οι περισσότεροι αντίπαλοι': 'Most opponents',
  'Οι περισσότεροι παίχτες σε μία μέρα': 'Most players in one day',
  'Ρεκόρ που δεν θέλει κανείς': 'Records nobody wants',
  'Σετ που κέρδισε ο καθένας': 'Sets won',
  'Συνεχόμενες μέρες στην κορυφή': 'Days in a row at the top',
  '29 ρεκόρ σε μία σελίδα, με βάθρο για το καθένα: No. 1, σερί, εκπλήξεις, κόντρες και οι πιο γεμάτες μέρες.': '29 records on one page, each with its podium: No. 1, streaks, upsets, rivalries and the busiest days.',
  'Τα περισσότερα Elo σε έναν αγώνα': 'Most Elo from one match',
  'Τα περισσότερα σετ': 'Most sets',
  'Τα περισσότερα σετ σε έναν αγώνα': 'Most sets in one match',
  'Τα περισσότερα σετ χωρίς να χάσει κανένα': 'Most sets without losing one',
  'Το club': 'The club',
  'Το καλύτερο ποσοστό νικών': 'Best win rate',
  'Το μεγαλύτερο διάλειμμα': 'Longest break',
  'Το μεγαλύτερο λευκό σκορ': 'Biggest whitewash',
  'Το μεγαλύτερο σερί νικών': 'Longest winning streak',
  'Το μεγαλύτερο τουρνουά': 'The biggest tournament',
  'Το περισσότερο Elo που χάθηκε σε μία μέρα': 'Most Elo lost in one day',
  'Το περισσότερο Elo σε μία μέρα': 'Most Elo gained in one day',
  'Το πιο ψηλά που έφτασε κάθε παίχτης': 'The highest each player reached',
  'Το υψηλότερο Elo': 'Highest Elo',
  'ήττες σερί': 'losses in a row',
  'αγώνας': 'match',
  'αντίπαλοι': 'opponents',
  'αντίπαλος': 'opponent',
  'μέρα': 'day',
  'νίκες σερί': 'wins in a row',
  'παίχτης': 'player',
  'σήμερα': 'today',
  'Όταν κάποιος καταγράφει αγώνα μου': 'When someone logs a match with me',
  'Η βαθμολογία κάθε δύο εβδομάδες': 'The ranking every two weeks',
  'Μόνο αυτά τα δύο, τίποτα άλλο.': 'Only these two, nothing else.',
  'Έγινε. Δεν θα σου ξαναστείλουμε αυτό το email. Το αλλάζεις όποτε θες στο προφίλ σου.': "Done. We won't send you this email again. You can change it any time on your profile.",
  '{logger} κατέγραψε τον αγώνα σας: {me} {a}-{b} {opponent}': '{logger} logged your match: {me} {a}-{b} {opponent}',
  'Δύο εβδομάδες στο {brand}: {count} αγώνες': 'Two weeks at {brand}: {count} matches',
  'Δύο εβδομάδες στο {brand}: 1 αγώνας': 'Two weeks at {brand}: 1 match',
  'Poures, η παρέα από το 2001. Παίζουμε για την πλάκα, με fair play.': 'Poures, friends since 2001. We play for fun, with fair play.',
  'Δεν θέλω αυτό το email': "I don't want this email",
  'Ρυθμίσεις email': 'Email settings',
  'Μπράβο, νίκη!': 'Nice win!',
  'Αυτή τη φορά ήττα': 'A loss this time',
  '{name} κατέγραψε τον αγώνα σας.': '{name} logged your match.',
  'Η βαθμολογία ενημερώνεται σε λίγο.': 'The ranking updates in a moment.',
  'αν κάτι δεν είναι σωστό, μπορείτε να το διορθώσετε ως {date}.': 'if anything is wrong, you can fix it until {date}.',
  'Δες τον αγώνα': 'See the match',
  'νέος': 'new',
  'Η βαθμολογία του δεκαπενθήμερου': 'Two-week ranking',
  'Καλημέρα, {name}!': 'Good morning, {name}!',
  'Οι δύο εβδομάδες {week} στο κορτ.': 'Two weeks on court: {week}.',
  'το Elo σου': 'your Elo',
  'η θέση σου': 'your rank',
  'Δεν έπαιξες αυτές τις δύο εβδομάδες. Κλείσε ένα παιχνίδι με την παρέα!': "You didn't play these two weeks. Set up a game with the gang!",
  '▲▼ θέσεις μέσα σε δύο εβδομάδες': '▲▼ places moved in two weeks',
  'Οι αγώνες του δεκαπενθήμερου': 'Matches of the two weeks',
  'εσύ': 'you',
  'και {count} ακόμα': 'and {count} more',
  'Δες την κατάταξη': 'See the ranking',
  'Η κατάταξη': 'Ranking',
  # Challenges
  'Email': 'Email',
  'Πρόκληση': 'Challenge',
  'Προκλήσεις': 'Challenges',
  'Προκλήσεις για αγώνα': 'Match challenges',
  'Μόνο αυτά, τίποτα άλλο.': 'Only these, nothing else.',
  '{name} σε προκαλεί σε αγώνα': '{name} challenges you to a match',
  '{name} δέχτηκε την πρόκλησή σου': '{name} accepted your challenge',
  '{name} είπε όχι': '{name} said no',
  '{name} είπε όχι: {emoji} {reason}': '{name} said no: {emoji} {reason}',
  'Ένα κανονικό ματς για Elo. Πες ναι ή όχι, και αν πεις ναι, κανονίστε μόνοι σας μέρα και γήπεδο.': 'A normal match for Elo. Say yes or no, and if yes, sort out the day and court between you.',
  'Κανονίστε μέρα και γήπεδο. Μόλις καταγραφεί ο αγώνας σας, η πρόκληση κλείνει.': 'Sort out a day and a court. Once your match is logged, the challenge closes.',
  'Αν δεν παίξετε ως {date}, η πρόκληση σβήνει μόνη της.': "If you don't play by {date}, the challenge disappears on its own.",
  'Απάντησε': 'Answer',
  'Δες τη σελίδα': 'See their page',
  'Πρόκληση σε άλλον': 'Challenge someone else',
  'δεν έχετε παίξει ποτέ': 'never played',
  'τελευταίο ματς {date}': 'last played {date}',
  'σβήνει {date}': 'ends {date}',
  'Κότα': 'Chicken',
  'Δεν έχω κουπόνια': 'Out of coupons',
  'Τραυματίας': 'Injured',
  'Δουλειά': 'Work',
  'Εκτός πόλης': 'Out of town',
  'Σε προκαλεί!': 'Challenges you!',
  'Περιμένεις απάντηση': 'Waiting for an answer',
  'Περιμένει απάντηση': 'Waiting for an answer',
  'Δεκτή': 'Accepted',
  'Κανονίστε μέρα και γήπεδο': 'Sort out a day and a court',
  'Δέχομαι': 'Accept',
  'ή όχι, γιατί:': 'or no, because:',
  'Προκάλεσε σε αγώνα όποιον δεν παίζεις συχνά.': "Challenge someone you don't often play.",
  'Προκάλεσε σε αγώνα όποιον δεν παίζεις συχνά. Ένα κανονικό ματς για Elo: κανονίζετε μόνοι σας, και μόλις καταγραφεί, η πρόκληση σβήνει. Αν δεν παίξετε σε {days} μέρες, σβήνει μόνη της.': "Challenge someone you don't often play. A normal match for Elo: you sort it out between you, and once it's logged the challenge disappears. If you don't play within {days} days, it disappears on its own.",
  'Οι προκλήσεις σου': 'Your challenges',
  'Ποιον να προκαλέσεις': 'Who to challenge',
  'Πρώτα όσοι παίζεις λιγότερο': 'The ones you play least come first',
  'Έχεις ήδη {n} προκλήσεις σε εκκρεμότητα. Περίμενε να παίξετε ή να σβήσουν.': 'You already have {n} challenges out. Wait until you play or they disappear.',
  'Σε εξέλιξη': 'In progress',
  'Η παρέα': 'The club',
  'Καμία πρόκληση αυτή τη στιγμή.': 'No challenges right now.',
  'Όλες': 'All',
  'Ώρα για το πρώτο σου ματς!': 'Time for your first match!',
  'Έχεις {weeks} εβδομάδες χωρίς ματς': "{weeks} weeks without a match",
  'Προκάλεσε κάποιον που δεν παίζεις συχνά.': "Challenge someone you don't often play.",
  'Δες όλους': 'See everyone',
  'Υπάρχει ήδη πρόκληση ανάμεσά σας.': "There's already a challenge between you two.",
  'Προκλήσεις γίνονται μόνο ανάμεσα σε παίκτες της κατάταξης.': 'Challenges are only between players on the ranking.',
  'Η πρόκληση για {name} στάλθηκε.': 'Challenge sent to {name}.',
  'Αυτή η πρόκληση δεν υπάρχει πια.': 'This challenge is gone.',
  'Τέλεια! Κανονίστε μέρα και γήπεδο.': 'Great! Sort out a day and a court.',
  'Εντάξει, την επόμενη φορά.': 'OK, next time.',
  'Πρόκληση: περιμένει απάντηση': 'Challenge: waiting for an answer',
  'Πρόκληση: δεκτή': 'Challenge: accepted',
}


def surface_name(surface):
  """The court surface in the current language: hard, clay or grass."""
  return gettext({'clay': u'Χώμα', 'grass': u'Γρασίδι'}.get(surface, u'Σκληρό'))
