"""The hidden /day-lewis/: the man who never acted.

He is the GOAT of his job, but that title is taken, so the page finds him another one. In
Greek an actor plays, like everybody in this club: he never did, he became somebody else.

One idea carries the page. Between "Action!" and "Cut!" everything changes but him. Each
of the five FILMS is a painted set that fills the picture. At the "Cut!" the set goes back
and the studio shows, with the coats, the Christmas table and the phone that were there
all along. He is the same drawing in the same place (macro/day_lewis.html), and only the
text next to it goes by (site/day-lewis.ts). Then whoever reads has a go: one button, and
nothing to do but stay in character (site/in-character.ts). Hidden like the tributes of
legends.py: nothing links here.

The scenes are our own drawings, with no film stills, posters or likeness in them, and what
is said under them (Film.said) is ours too. The stories are not:
- My Left Foot: The Irish Times, "My Left Foot at 30" (2019), for his screen mother and
  the boy who played him as a child, tcm.com for the wheelchair, Wikipedia for the crew.
- The Last of the Mohicans: The New York Times, 5 July 1992, for the rifle at Christmas
  dinner, and The Telegraph for the joke of the director.
- Gangs of New York: The Daily Telegraph, 22 February 2008, and The Independent for the
  coat and the medicine, Rolling Stone, 6 March 2003, for Eminem, The Independent, 18
  December 2022, for the producer, nychealthandhospitals.org for the hospital of 1736.
- There Will Be Blood: Parade, 15 January 2008, for the mother of the boy, Entertainment
  Weekly for the milkshake.
- Lincoln: Time Out, 21 February 2013, for the envelope, TIME, 2012, for the messages.
- The rest: TIME, 21 March 1994, quadcinema.com for the two films of 7 March 1986,
  filmsite.org for the one where he won't play tennis, W Magazine for the dress, The Big
  Issue (2025) for the water, Rolling Stone (2025) for the goodbye of 2017.

Left out on purpose: the ribs he broke and the actor who ran away from him, because the
people who were there say that neither happened, and an agreement that the parents of child
actors are said to have signed, because we found nobody who tells it.

No App Engine imports.
"""

import collections

from legends import Photo

NAME = 'Daniel Day-Lewis'
TITLE = 'Ο άνθρωπος που δεν έπαιξε ποτέ'
LINE = 'Όλοι οι άλλοι παίζουν. Εκείνος γίνεται.'

PHOTOS = (
  Photo(
    'day-lewis-1.jpg',
    'Ο Daniel Day-Lewis χαμογελάει κάτω από το καπέλο του',
    'Paul_Thomas_Anderson_&_Daniel_Day-Lewis.jpg',
    'Jürgen Fauth',
    'CC BY-SA 2.0',
  ),
)

# key: its drawings in macro/day_lewis.html. paint: its colour. there: the year he is in,
# and here: the one of everybody else, when it was made. original: its name where it comes
# from, and out: the year it came out. who: the part. story: what the camera saw, and heard:
# what it heard, under the picture. behind: the heading of what it didn't see, tale: the
# rest, and said: what they told him.
Film = collections.namedtuple(
  'Film', 'key paint there here title original out who story heard behind tale said'
)

FILMS = (
  Film(
    key='foot',
    paint='--oc-teal-5',
    there=1954,
    here=1988,
    title='Το αριστερό μου πόδι',
    original='My Left Foot',
    out=1989,
    who='Christy Brown',
    story='Ο Christy γεννιέται στο Δουβλίνο με εγκεφαλική παράλυση και όλοι νομίζουν ότι δεν '
    'καταλαβαίνει. Ώσπου πιάνει μια κιμωλία με το αριστερό του πόδι και γράφει στο πάτωμα '
    '«MOTHER». Μετά γίνεται ζωγράφος και συγγραφέας.',
    heard='[μια κιμωλία γράφει στο πάτωμα]',
    behind='Τον τάιζε η μαμά της ταινίας',
    tale='Δεν σηκώθηκε από το αμαξίδιο σε όλα τα γυρίσματα. Το συνεργείο τον περνούσε πάνω '
    'από τα καλώδια, και η Brenda Fricker, η μαμά του στην ταινία, τον τάιζε στην καντίνα. '
    'Άντεξε μια εβδομάδα: «Φάε μόνος σου. Εγώ πάω για μπιλιάρδο». Στο τέλος πήραν και οι '
    'δύο Όσκαρ.',
    said='– Ένα, δύο, τρία, και πάνω!',
  ),
  Film(
    key='mohicans',
    paint='--oc-green-5',
    there=1757,
    here=1991,
    title='Ο τελευταίος των Μοϊκανών',
    original='The Last of the Mohicans',
    out=1992,
    who='Hawkeye',
    story='Πόλεμος στα δάση της Αμερικής. Ο Hawkeye, που μεγάλωσε με τους Μοϊκανούς, τρέχει να '
    'σώσει την Cora και δεν σταματάει να τρέχει μέχρι τους τίτλους. Της ζητάει μόνο να '
    'μείνει ζωντανή. Θα τη βρει.',
    heard='Μείνε ζωντανή! Θα σε βρω!',
    behind='Το τουφέκι στο χριστουγεννιάτικο τραπέζι',
    tale='Έζησε έναν μήνα στο δάσος. Έμαθε να βρίσκει ίχνη, να φτιάχνει κανό και να γεμίζει '
    'το τουφέκι του τρέχοντας. Ζύγιζε πεντέμισι κιλά και το είχε παντού μαζί του, ακόμα '
    'και στο τραπέζι των Χριστουγέννων. «Αν δεν το είχε σκοτώσει ο ίδιος, δεν το έτρωγε», '
    'έλεγε ο σκηνοθέτης.',
    said='– Το τουφέκι θα φάει μαζί μας;',
  ),
  Film(
    key='gangs',
    paint='--oc-red-6',
    there=1863,
    here=2001,
    title='Συμμορίες της Νέας Υόρκης',
    original='Gangs of New York',
    out=2002,
    who='Bill the Butcher',
    story='Στα Five Points κάνει κουμάντο ο Bill ο Χασάπης: ψηλό καπέλο, γυάλινο μάτι, '
    'μαχαίρια που δεν αστοχούν. Ο DiCaprio μπαίνει στη συμμορία του για να πάρει εκδίκηση '
    'και σχεδόν τον συμπαθεί. Το ίδιο θα πάθεις κι εσύ.',
    heard='[μαχαίρια που ακονίζονται]',
    behind='Αυτό το μπουφάν δεν υπάρχει ακόμα',
    tale='Χειμώνας στη Ρώμη, και κρύωνε. Του έδωσαν ένα ζεστό παλτό και είπε όχι: το 1863 δεν '
    'υπήρχε. Έπαθε πνευμονία και δεν ήθελε ούτε φάρμακα από το μέλλον. Στο τέλος τον '
    'έπεισαν: νοσοκομείο, στο κάτω κάτω, η Νέα Υόρκη είχε από το 1736. Από τον αιώνα μας '
    'δέχτηκε μόνο τον Eminem, κάθε πρωί κατά τις πέντε.',
    said='– Bill, έχει παγωνιά. Πάρε το μπουφάν.',
  ),
  Film(
    key='blood',
    paint='--oc-orange-6',
    there=1911,
    here=2006,
    title='Θα χυθεί αίμα',
    original='There Will Be Blood',
    out=2007,
    who='Daniel Plainview',
    story='Καλιφόρνια. Ο Daniel Plainview ψάχνει πετρέλαιο, με ένα αγόρι δίπλα του για να τον '
    'εμπιστεύονται, και το βρίσκει κάτω από ένα ράντσο με κατσίκες. Όσο πλουτίζει, τόσο '
    'μένει μόνος. Όλα τελειώνουν σε ένα μπόουλινγκ, με ένα milkshake.',
    heard='Πίνω το milkshake σου!',
    behind='Η μαμά του μικρού νοίκιασε λάθος ταινία',
    tale='Το αγόρι δεν ήταν ηθοποιός, και η μαμά του, αστυνομικός στο Τέξας, ήθελε να δει με '
    'ποιον θα δουλέψει. Νοίκιασε το Gangs of New York και τρόμαξε. Της έστειλαν γρήγορα το '
    'The Age of Innocence και ηρέμησε. Όσο για το πετρέλαιο, είχε μέσα ό,τι βάζουν και τα '
    'McDonald’s στο milkshake σοκολάτα.',
    said='– Με αυτόν θα παίζει ο γιος μου;',
  ),
  Film(
    key='lincoln',
    paint='--oc-blue-5',
    there=1865,
    here=2011,
    title='Λίνκολν',
    original='Lincoln',
    out=2012,
    who='Abraham Lincoln',
    story='Ουάσινγκτον, τέλος του πολέμου. Ο Αβραάμ Λίνκολν μαζεύει ψήφους, μία μία, για να '
    'καταργηθεί η δουλεία. Μιλάει χαμηλά, λέει ιστορίες εκεί που όλοι βιάζονται, και στο '
    'τέλος λένε ναι και κάποιοι που είχαν πει όχι.',
    heard='[το ρολόι του προέδρου]',
    behind='Μηνύματα από το 1865',
    tale='Διάβασε πάνω από εκατό βιβλία. Έστειλε τη φωνή του στον Spielberg σε έναν φάκελο με '
    'νεκροκεφαλή, για να μην τον ανοίξει κανένας άλλος. Στη Sally Field, που έκανε τη '
    'γυναίκα του, έστελνε SMS με υπογραφή «Yours, A.», κι εκείνη απαντούσε σαν Mary Todd. '
    'Δέκα χρόνια πριν, ως Bill, είχε πετάξει ένα μαχαίρι στην αφίσα του προέδρου.',
    said='– Κύριε Πρόεδρε, χτυπάει το κινητό σας.',
  ),
)

# What this is called: (icon, whose word it is, the word).
CALLED = (
  (
    'people-fill',
    'Όπως το λένε όλοι',
    'Method acting. Δεν κάνεις πως είσαι κάποιος, ζεις σαν αυτόν, κι ας έσβησε η κάμερα. '
    'Ξεκίνησε από τον Stanislavski στη Μόσχα και έγινε γνωστό στη Νέα Υόρκη.',
  ),
  (
    'water',
    'Όπως το λέει εκείνος',
    'Καμία μέθοδος. Αν έκανες τόσο δρόμο για να μπεις στο νερό, μένεις μέσα και '
    'πλατσουρίζεις. Δεν μπαινοβγαίνεις σε κάθε διάλειμμα.',
  ),
  (
    'emoji-smile-fill',
    'Όπως το λέει ένα παιδί',
    'Ο Hugh O’Conor έκανε τον Christy μικρό. Στο φαγητό, λέει, ο Daniel ήταν ακόμα στο '
    'αμαξίδιο και με τη φωνή του ρόλου, αλλά απαντούσε στο όνομά του και κουβέντιαζε κανονικά.',
  ),
  (
    'bank2',
    'Όπως το έλεγαν οι αρχαίοι',
    'Τον ηθοποιό τον έλεγαν υποκριτή. Σήμερα έτσι λέμε όποιον κάνει πως είναι άλλος, και '
    'ηθοποιό αυτόν που φτιάχνει χαρακτήρα. Εκείνος πήγε κατευθείαν στο δεύτερο.',
  ),
)

# The take of whoever reads, and what tries to get you out of the part: (after how many
# seconds, what they say, the button that is suddenly there, and what it means that you
# pressed it).
TAKE = 30  # seconds
TEMPTATIONS = (
  (
    3,
    'Έχει παγωνιά σήμερα. Να σου φέρω ένα μπουφάν;',
    'Φέρ’ το',
    'Πήρες το μπουφάν. Λογικό. Μόνο που το 1863 δεν υπήρχε.',
  ),
  (8, 'Σε παίρνει η μαμά σου.', 'Απάντησε', 'Στη μαμά απαντάμε πάντα. Και οι πρόεδροι.'),
  (
    13,
    'Διάλειμμα! Έφεραν τυρόπιτες.',
    'Έρχομαι',
    'Για μια τυρόπιτα χάθηκαν μεγάλοι ρόλοι.',
  ),
  (
    18,
    'Cut! Τέλος για σήμερα, χαλάρωσε.',
    'Ουφ',
    'Άκουσες «Cut!» και το πίστεψες. Εκείνος δεν το πίστεψε ποτέ.',
  ),
  (
    24,
    'Έχει γήπεδο σε μισή ώρα. Παίζεις;',
    'Παίζω!',
    'Για ένα γήπεδο βγαίνεις από κάθε ρόλο. Είσαι δικός μας άνθρωπος.',
  ),
)
MOVED = 'Κάτι άγγιξες. Πάει το πλάνο.'
LEFT = 'Έφυγες από τη σκηνή. Το έκανε κι εκείνος μία φορά, στον Άμλετ.'
WON = 'Ούτε που ανοιγόκλεισες τα μάτια. Η Χρυσή Πατάτα είναι δική σου.'

LIFE = (
  (
    1957,
    'Γεννιέται με ποίημα',
    'Το έγραψε για εκείνον ο μπαμπάς του, ο ποιητής Cecil Day-Lewis. Η μαμά του ήταν ηθοποιός '
    'και ο παππούς του διηύθυνε κινηματογραφικό στούντιο.',
  ),
  (
    1969,
    'Ένα τραπέζι του πινγκ πονγκ',
    'Το έφτιαξε στα δώδεκα, στο σχολείο. «Όλη μου η φιλοδοξία μπήκε σε αυτό το τραπέζι», '
    'είπε. Στο σπίτι έπαιζαν σε αυτό για χρόνια.',
  ),
  (
    1971,
    'Πρώτο μεροκάματο: δύο λίρες',
    'Του τις έδωσαν για να χαλάσει ακριβά αυτοκίνητα στο Sunday Bloody Sunday. «Παράδεισος», '
    'λέει ακόμα.',
  ),
  (
    1986,
    'Δύο άλλοι, την ίδια μέρα',
    'Στις 7 Μαρτίου βγαίνουν στη Νέα Υόρκη δύο ταινίες του. Στη μία είναι πανκ. Στην άλλη, το '
    'A Room with a View, είναι ένας σνομπ που αρνείται να παίξει τένις. Το είπαμε: δεν '
    'έπαιξε ποτέ.',
  ),
  (
    1989,
    'Φεύγει στη μέση του Άμλετ',
    'Εθνικό Θέατρο, Λονδίνο. Την ώρα που βγαίνει το φάντασμα του πατέρα, λυγίζει και φεύγει '
    'από τη σκηνή. Στο θέατρο δεν ξαναγύρισε.',
  ),
  (
    1999,
    'Μαθητευόμενος τσαγκάρης',
    'Αφήνει το σινεμά και πιάνει δουλειά στη Φλωρεντία, στο εργαστήριο του Stefano Bemer. '
    'Οχτώ μήνες φτιάχνει παπούτσια στο χέρι.',
  ),
  (
    2017,
    'Μόδιστρος, και αντίο',
    'Για το Phantom Thread μαθαίνει να ράβει και ξαναφτιάχνει ένα φόρεμα Balenciaga. Το πιο '
    'δύσκολο ήταν η μασχάλη. Μετά ανακοινώνει ότι σταματάει.',
  ),
  (
    2025,
    'Γυρίζει, για τον γιο του',
    'Στην Anemone, που σκηνοθέτησε ο Ronan. Όσο για εκείνο το αντίο: «Καλύτερα να είχα '
    'κρατήσει το στόμα μου κλειστό».',
  ),
)

# As they are at the end of 2026. He has come back once already, so look again every year.
NUMBERS = (
  ('3', 'Όσκαρ Α΄ ανδρικού ρόλου. Κανένας άλλος άντρας δεν έχει τόσα'),
  ('100+', 'βιβλία, για να γίνει Λίνκολν'),
  ('8', 'μήνες μαθητευόμενος σε τσαγκάρη'),
  ('7', 'ταινίες από το 1998. Δεν βιάζεται'),
)

LESSONS = (
  (
    'journal-bookmark-fill',
    'Πρώτα η προετοιμασία',
    'Δύο χρόνια ετοίμαζε έναν ρόλο. Εσύ ζεσταίνεσαι δύο λεπτά και μετά σου φταίει η ρακέτα.',
  ),
  (
    'lock-fill',
    'Μείνε μέσα',
    'Στο 5-2 δεν κοιτάς το κινητό. Το ματς τελειώνει όταν τελειώσει, όχι όταν βαρεθείς.',
  ),
  (
    'gem',
    'Λίγα και καλά',
    'Δεν χρειάζεται κάθε μπαλάκι να είναι winner. Ούτε κάθε χρόνος να έχει ταινία.',
  ),
  (
    'snow',
    'Εσύ πάρε το μπουφάν',
    'Αυτό μην το αντιγράψεις. Τον Γενάρη στο γήπεδο κάνει κρύο, και με την πνευμονία Όσκαρ '
    'δεν πήρε.',
  ),
)

# The end credits, in order of appearance. The goat of the ranch is the only one on the
# page. The year is the one that he is in, as films write it: MDCCCLXIII is 1863.
HIMSELF = 'ο εαυτός του'
CAST = (
  *((film.who, HIMSELF) for film in FILMS),
  ('Η κατσίκα', 'G.O.A.T.'),
  (NAME, 'δεν εμφανίστηκε'),
)
NEVER_MET = 'Δεν γνώρισα ποτέ τον Daniel Day-Lewis στην ταινία. Ήταν πάντα ο Bill ο Χασάπης.'
PRODUCER = 'Michael Hausman, παραγωγός του Gangs of New York'
COPYRIGHT = 'MDCCCLXIII'
