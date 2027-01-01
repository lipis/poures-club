"""What there is to say about Málaga, where the big summer camp of the Academy is and where our
players go off season (2027-01-01: "dig deep into the Malaga, the beaches, how fun is
there to play tennis ... it's our favorite place").

1. A day there is one picture with four hours on it, and whoever looks picks the hour. It says
   how we like it, and it isn't the programme of a camp.
2. Nothing here says when the next one is or where we stay. Whose home is there isn't said
   either: only that some of us have one.
3. The clubs of the coast are a number, without their names, so that nobody thinks that they
   are partners of ours.

The numbers are of others, looked up on 2027-01-01:
  aemet.es, station 6155A, averages of 1981-2010: the warmest hour, the sun and the rain
  seatemperature.net: the sea
  spain.info: how long and how wide the beaches are
  andalucia.com, its page about the Baños del Carmen and its list of the tennis clubs of the
    coast (7 courts of clay in one, 6 and 5 in two more), and historiadelartemalaga.es
  theolivepress.es, 23 July 2017: the sardines and the king
  malagaguru.com: the coffees, as the Café Central had them on its wall. Not everybody agrees on
    how much milk goes in each
No App Engine imports."""

import collections

# key: what is in the picture (macro/malaga.html).
Hour = collections.namedtuple('Hour', 'key at name line')
DAY = [
  Hour(
    'court', '08:00', 'Χώμα', 'Στο γήπεδο πριν μας βρει ο ήλιος. Οι κάλτσες δεν ξανασπρίζουν ποτέ.'
  ),
  Hour(
    'siesta',
    '14:00',
    'Σιέστα',
    'Τέτοια ώρα δεν παίζει κανείς. Το λέει και ο προπονητής, με κλειστά μάτια.',
  ),
  Hour('sea', '18:00', 'Θάλασσα', 'Οι επαγγελματίες το λένε αποθεραπεία. Εμείς το λέμε βουτιά.'),
  Hour(
    'espetos', '21:30', 'Espetos', 'Έξι σαρδέλες σε ένα καλάμι, δίπλα στο κύμα, σε φωτιά από ελιά.'
  ),
]

Fact = collections.namedtuple('Fact', 'number text')
CLAY = [
  Fact(
    1918,
    'Ανοίγουν τα Baños del Carmen, πάνω στο κύμα. Εκεί έγινε το πρώτο τουρνουά τένις της πόλης.',
  ),
  Fact(
    18,
    'χωμάτινα γήπεδα έχουν τρία clubs μόνο, πιο κάτω στην ακτή. Δικαιολογία δεν υπάρχει.',
  ),
  Fact(2024, 'Στη Μάλαγα παίζει ο Rafa το τελευταίο ματς της καριέρας του, στο Davis Cup.'),
]

SUN = 2905  # hours in a year
# August and December: (what, how much, how much, whether it is in degrees).
Row = collections.namedtuple('Row', 'icon name summer winter degrees')
SEASONS = [
  Row('thermometer-sun', 'Στο γήπεδο το μεσημέρι', 30.8, 17.5, True),
  Row('water', 'Μέσα στη θάλασσα', 23, 17, True),
  Row('sun', 'Ώρες ήλιου τον μήνα', 316, 160, False),
  Row('umbrella', 'Μέρες με βροχή', 0.5, 6.6, False),
]

# In metres.
Beach = collections.namedtuple('Beach', 'name length width line')
BEACHES = [
  Beach(
    'La Malagueta',
    1200,
    45,
    'Δίπλα στο λιμάνι. Βγαίνεις από την πόλη και είσαι ήδη με το μαγιό.',
  ),
  Beach(
    'Pedregalejo',
    1200,
    20,
    'Μικρές παραλίες στη σειρά, και ένας πεζόδρομος που τις ενώνει. Ό,τι πρέπει για αποκατάσταση.',
  ),
  Beach(
    'El Palo',
    1200,
    25,
    'Βάρκες ψαράδων και σαρδέλες. Εδώ έμαθε και ένας βασιλιάς να τρώει με τα χέρια.',
  ),
]

# How much of the glass is coffee, in percent. The rest is milk.
COFFEES = [
  ('Solo', 100),
  ('Largo', 90),
  ('Semilargo', 80),
  ('Solo corto', 60),
  ('Mitad', 50),
  ('Entrecorto', 40),
  ('Corto', 30),
  ('Sombra', 20),
  ('Nube', 10),
]
