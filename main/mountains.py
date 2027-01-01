"""The mountains of Snow: where we go, what there is up there, what it costs and where to sleep.
The first one is the 3-5 Pigadia, on the Vermio over Naousa.

- What doesn't change by the day is in here, as the ski centre and the places to sleep say it on
  their own pages, with the day when somebody has read them. What nobody says for sure isn't.
- The runs and the lifts are drawn on the real ground, by site/mountain.ts. bin/mountain.py makes
  the file with both, and `lines` says which of its lines is which. A run has the colour and the
  length that the ski centre gives it. OpenStreetMap has no names for the runs, so they were
  matched by where each starts and ends and how long it is. What matches nothing has no name.
- Whoever runs Snow has the last word (model.Mountain): whether it is open, a line for today, every
  price, what there is and the places to sleep. What they haven't touched is what is in here. What
  they say of the day is gone with it: nobody has to remember to take it down.
- The weather is in mountain_weather.py.

A new one is a Mountain in MOUNTAINS, and its file."""

import collections
from datetime import date
import re

GREEN, BLUE, RED, BLACK = 'green', 'blue', 'red', 'black'
COLOURS = {GREEN: 'Εύκολη', BLUE: 'Μέτρια', RED: 'Δύσκολη', BLACK: 'Πολύ δύσκολη'}

# A run or a lift. long: metres, None when nobody says. down: metres from its top to its end.
# lines: the ones of its file. said: whatever else there is to know.
Run = collections.namedtuple('Run', 'key name colour long down lines said', defaults=('',))
Lift = collections.namedtuple('Lift', 'key name long hours lines')
# What there is: icon, name, and a line for it.
Thing = collections.namedtuple('Thing', 'icon name line')
# What a pass costs, in euros: on a weekday, and on a weekend or a holiday.
Price = collections.namedtuple('Price', 'name weekday weekend')
# A page of theirs, in Greek and in English.
Link = collections.namedtuple('Link', 'icon name url abroad')
# A place to sleep. price: euros a night, None when they only say it for the days that you ask.
Stay = collections.namedtuple('Stay', 'name phone url price line', defaults=(None, ''))
# What a night costs around there: of whatever had a price, up to so many kilometres away, the
# least and the most euros, and the page where somebody has seen them.
Nights = collections.namedtuple('Nights', 'km low high url')
# line: the whole of it, in two sentences. gone: what is in its file and not on the mountain any
# more. more: what is there and not on the map, as (name, line). rental, lessons: (name, euros),
# the same every day. note: what else to know before looking for a bed. door: where the road ends.
Mountain = collections.namedtuple(
  'Mountain',
  'key name place line low high lat lon runs lifts gone more things passes rental lessons stays '
  'note nights phone door links read_on',
)

PIGADIA = Mountain(
  key='3-5-pigadia',
  name='3-5 Πηγάδια',
  place='Βέρμιο, 17 χλμ. από τη Νάουσα',
  line='Δέκα πίστες, ένας εναέριος και τέσσερα συρόμενα. Από πλαγιά για την πρώτη φορά ως κόκκινες '
  'που ξεκινάνε σχεδόν από τα 2.000 μέτρα.',
  low=1430,
  high=2005,
  lat=40.6340,
  lon=21.9690,
  runs=(
    Run('paradeisos-2', 'Παράδεισος 2', GREEN, 400, 70, ('w136634116',)),
    Run('filippos-2', 'Φίλιππος 2', GREEN, 550, 110, ('w136634118',)),
    Run('paradeisos', 'Παράδεισος', BLUE, 1000, 220, ('w170305652', 'w136634121', 'w308855857')),
    Run('louki', 'Λούκι', RED, 1000, 235, ('w136634106',)),
    Run('aristotelis', 'Αριστοτέλης', RED, 1400, 500, ('w136634090', 'w136634109', 'w136634110')),
    Run(
      'filippos',
      'Φίλιππος',
      BLACK,
      900,
      390,
      ('w136634092',),
      'Τα τελευταία χρόνια μένει κλειστή.',
    ),
    Run(
      'others',
      'Χωρίς όνομα',
      BLUE,
      None,
      None,
      ('w136634104', 'w170305653', 'w170305657', 'w136634125', 'w136634095'),
      'Οι υπόλοιπες μπλε. Πώς τις λένε δεν το βρήκαμε.',
    ),
    Run(
      'short',
      'Μια μικρή μαύρη',
      BLACK,
      None,
      None,
      ('w136634100',),
      'Απότομη, και χωρίς όνομα κι αυτή.',
    ),
  ),
  lifts=(
    Lift('chair', 'Εναέριος', 1580, '09:00-15:45', ('w294186661',)),
    Lift('s1', 'Σ1 Φίλιππος', 673, '09:00-15:45', ('w294186659',)),
    Lift('s2', 'Σ2 Αρχαρίων', 410, '09:00-15:45', ('w1016432640',)),
    Lift('s3', 'Σ3 Μέση', 822, '09:00-15:45', ('w136634099',)),
    Lift('s4', 'Σ4 Λούκι', 781, '10:00-15:00', ('w294186660',)),
  ),
  gone=('w1016432641',),  # a rope for beginners: they have carpets now
  more=(
    ('Πίστα για την πρώτη φορά', '60 μέτρα, με δύο κυλιόμενους διαδρόμους.'),
    ('Πίστα για έλκηθρα', 'Το έλκηθρο το νοικιάζεις εκεί.'),
    ('Πίστα αντοχής, 5 χλμ.', 'Για σκι αντοχής.'),
  ),
  things=(
    Thing('bag-check', 'Ενοικίαση', 'Σκι, snowboard, μπότες και κράνη. Έχε μαζί σου ταυτότητα.'),
    Thing('mortarboard', 'Σχολή', 'Σκι και snowboard, από την πρώτη φορά.'),
    Thing(
      'cup-hot',
      'Τέσσερα μέρη για φαγητό',
      'Lift Bar, Chalet στην κορυφή, Après Ski Bar και καντίνα.',
    ),
    Thing(
      'train-front',
      'Mountain coaster',
      'Τρενάκι στην πλαγιά, 10:30-15:30. 6 € η βόλτα, 4 € ως 8 χρονών.',
    ),
    Thing('snow2', 'Snowmobile', 'Για βόλτα πάνω στο βουνό.'),
    Thing('p-square', 'Πάρκινγκ δωρεάν', 'Δύο, δίπλα στη βάση.'),
    Thing('ev-station', 'Φορτιστές', 'Για ηλεκτρικά αυτοκίνητα, στο πάρκινγκ.'),
    Thing('camera-video', 'Κάμερες', 'Βλέπεις το χιόνι πριν ξεκινήσεις.'),
  ),
  passes=(
    Price('Ημερήσια κάρτα', 17, 22),
    Price('Φοιτητές', 14, 20),
    Price('Μαθητές, 6-18', 14, 17),
    Price('Ως 6 χρονών, με γονιό', 10, 10),
    Price('Πάνω από 65', 14, 22),
    Price('Από τη 1 το μεσημέρι', 12, 14),
    Price('Μόνο η πίστα για αρχάριους', 12, 14),
    Price('Εναέριος χωρίς σκι', 10, 10),
  ),
  rental=(
    ('Σετ σκι', 20),
    ('Σετ snowboard', 20),
    ('Παιδικό σετ', 16),
    ('Κράνος', 5),
  ),
  lessons=(
    ('Ομαδικό για αρχάριους, 1 ώρα', 25),
    ('Ιδιαίτερο, 1 ώρα', 40),
    ('Ιδιαίτερο για δύο, 1 ώρα', 70),
  ),
  stays=(
    Stay(
      'Naoussa Mountain Resort',
      '+302332044100',
      'https://www.naoussaresort.gr/',
      line='Στον Άγιο Παύλο, 7 λεπτά με το αυτοκίνητο.',
    ),
    Stay(
      'Sfendamos Wood Village',
      '+302332044844',
      'https://sfendamos.reserve-online.net/',
      line='Ξύλινα σαλέ με τζάκι, στον Άγιο Παύλο κι αυτά.',
    ),
    Stay(
      'Ξενώνας Νιάουστα',
      '+302332022374',
      'https://www.niaousta.com/contact.asp',
      line='Στη Μηλίτσα, έξω από τη Νάουσα.',
    ),
    Stay(
      'Παλαιά Πόλη',
      '+302332052520',
      'https://www.paleapoli.gr/',
      line='Boutique hotel μέσα στη Νάουσα.',
    ),
    Stay(
      'Εσπερίδες',
      '+302332020250',
      'https://esperideshotel.gr/',
      line='Έξω από τη Νάουσα, στον δρόμο για τη Βέροια.',
    ),
    Stay(
      'Καταφύγιο του ΕΟΣ Νάουσας',
      '+302332028567',
      '',
      line='Πάνω στο βουνό. Πάρε πρώτα τηλέφωνο.',
    ),
  ),
  note='Το ξενοδοχείο πάνω στις πίστες είναι κλειστό. Ο στόχος είναι να ανοίξει το καλοκαίρι του '
  '2027.',
  nights=Nights(
    25,
    103,
    123,
    'https://el.hotels.com/de770951426337517568/xenodocheia-konta-se-chionodromiko-kentro-3-5-'
    'pegadia-naousa-ellada/',
  ),
  phone='+302332102025',
  door=(40.6418015, 21.9661415),
  links=(
    Link(
      'broadcast',
      'Τι είναι ανοιχτό τώρα',
      'https://35pigadia.com/katastasi-leitourgias/',
      'https://35pigadia.com/en/operating-status/',
    ),
    Link(
      'camera-video',
      'Κάμερες',
      'https://35pigadia.com/kameres/',
      'https://35pigadia.com/kameres/',
    ),
    Link(
      'ticket-perforated',
      'Όλες οι τιμές',
      'https://35pigadia.com/timokatalogos/',
      'https://35pigadia.com/en/price-list/',
    ),
    Link(
      'mortarboard',
      'Κλείσε μάθημα',
      'https://35pigadia.com/scholi-ski-snowboard/',
      'https://35pigadia.com/en/ski-snowboard-school/',
    ),
  ),
  read_on=date(2027, 1, 1),
)

MOUNTAINS = {one.key: one for one in (PIGADIA,)}

###############################################################################
# What whoever runs Snow says of it
###############################################################################
OPEN, CLOSED = 'open', 'closed'
STATES = {'': 'Δεν λέω', OPEN: 'Ανοιχτό', CLOSED: 'Κλειστό'}
LINE, LIST = 140, 2000  # letters
DEAREST = 999  # euros
URL = re.compile(r'https?://[^\s<>"]+\Z')
PHONE = re.compile(r'\+?[\d ()-]{6,20}\Z')


def rows_of(text, row_of):
  """What is in a box with one of them in every line. A ValueError has the line that we can't
  read."""
  return [row_of(line.strip()) for line in (text or '').splitlines() if line.strip()]


def stay_of(line):
  """'Name | phone | link | euros', in any order after the name and with any of them left out."""
  name, *rest = (part.strip() for part in line.split('|'))
  found = {}
  for part in filter(None, rest):
    price = re.fullmatch(r'(\d{1,3}) ?€?', part)
    if price:
      what, value = 'price', int(price[1])
    elif URL.match(part):
      what, value = 'url', part
    elif PHONE.match(part):
      what, value = 'phone', re.sub(r'[^\d+]', '', part)
    else:
      raise ValueError(line)
    if what in found:
      raise ValueError(line)
    found[what] = value
  if not name:
    raise ValueError(line)
  return Stay(name, found.get('phone', ''), found.get('url', ''), found.get('price'))


def stays_text(stays):
  return '\n'.join(
    ' | '.join(
      filter(None, (one.name, one.phone, one.url, '%d €' % one.price if one.price else ''))
    )
    for one in stays
  )


def with_lines(stays, mountain):
  """What we know of a place stays with it, for as long as it has the same name."""
  lines = {one.name: one.line for one in mountain.stays}
  return [one._replace(line=lines.get(one.name, '')) for one in stays]


def thing_of(line, mountain):
  """'Name | a line for it'. What we know keeps its icon."""
  name, _, said = (part.strip() for part in line.partition('|'))
  if not name:
    raise ValueError(line)
  icon = next((one.icon for one in mountain.things if one.name == name), 'check-lg')
  return Thing(icon, name, said)


def things_text(things):
  return '\n'.join(' | '.join(filter(None, one[1:])) for one in things)


def prices_of(mountain):
  """Every price of it by its name, as a list of euros: on a weekday and on a weekend, or only one
  for what costs the same every day."""
  passes = {name: euros for name, *euros in mountain.passes}
  return passes | {name: [euros] for name, euros in (*mountain.rental, *mountain.lessons)}


# What the page has: what is in here, with what they have said on top of it. said_at: when they
# said it, in UTC, and None when there is nothing for today. prices: as in prices_of(). is_changed:
# some of them are theirs. is_ours: the places to sleep are the ones in here, and so is what we know
# of the nights.
Now = collections.namedtuple('Now', 'state line said_at prices is_changed things stays is_ours')


def now(mountain, said_db, today):
  """said_db: the model.Mountain of it, or None."""
  prices = prices_of(mountain)
  if not said_db:
    return Now('', '', None, prices, False, mountain.things, mountain.stays, True)
  # A price that we don't have any more, or not for the same days, is an old one.
  theirs = {
    name: euros
    for name, euros in (said_db.prices or {}).items()
    if len(prices.get(name, ())) == len(euros)
  }
  state, line = (said_db.state, said_db.line) if said_db.said_on == today else ('', '')
  things = rows_of(said_db.things, lambda line: thing_of(line, mountain))
  stays = with_lines(rows_of(said_db.stays, stay_of), mountain)
  return Now(
    state,
    line,
    said_db.modified if state or line else None,
    prices | theirs,
    bool(theirs),
    things or mountain.things,
    stays or mountain.stays,
    not stays,
  )
