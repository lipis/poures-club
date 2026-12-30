"""Everybody who runs or rides is an animal, and no two are the same (Lipis, 2026-12-30: a
profile for every athlete, unique to each of them, with some love in it).

1. Which one it is comes from what they have done: the records and the total that the pages of
   the two clubs show to everybody (garmin_club.py). Every animal asks for something that has
   to be true of them, and says how true it is, out of a hundred (claims).
2. The strongest claim is heard first, and then neither the animal nor whoever got it is
   there for the next one (pick). So an animal can change hands, once somebody goes further.
   The last two of the list are true of everybody. After those comes whatever somebody is on
   the way to (_on_the_way), and at the very end any animal at all: two of us share one only
   when there are more of us than of them.
3. Whoever shows no records is an egg: no numbers, and nobody knows what will come out.
4. The page of each one reads like a guide to the animals (guide): where it lives, what it
   eats, how fast it goes. The numbers in there are theirs, and the rest is ours.

Nothing is saved, so there is nothing to choose and nothing to keep up to date. The drawings
are in templates/macro/athlete_animal.html, with the same keys, and so are the pictures of
og/animals.zip. The texts are Greek source text, and none of them says "he" or "she". All of
it is pure."""

import collections
import itertools

import coach
import garmin_club

from coach import CLIMB
from coach import FAR_RIDE
from coach import FAR_RUN
from coach import FORTY_K
from coach import MARATHON
from coach import Measure
from coach import NAMES
from coach import TIMED
from garmin_club import LENGTHS

KM, MILE = 1, 2
FOOT, WHEELS, BOTH = 'foot', 'wheels', 'both'

# latin: what a book would call it. line: what there is to say about it. eats: for the guide.
# side: what it goes on, None when that is all the same to it.
Animal = collections.namedtuple('Animal', 'key name latin line eats side', defaults=(None,))
ANIMALS = {
  animal.key: animal
  for animal in (
    Animal(
      'wolf',
      'Λύκος',
      'Patata lupus',
      'Όταν οι άλλοι γυρίζουν σπίτι, εδώ αρχίζει το ζέσταμα.',
      'Τζελ, με γεύση που κανείς δεν κατάλαβε ποτέ.',
      FOOT,
    ),
    Animal(
      'goat',
      'Αγριοκάτσικο',
      'Patata montana',
      'Εκεί που τελειώνει ο δρόμος, αρχίζει η δουλειά.',
      'Ό,τι βρει στον δρόμο. Και τον δρόμο.',
    ),
    Animal(
      'eagle',
      'Αετός',
      'Patata aquila',
      'Από εκεί πάνω οι στροφές φαίνονται μικρές.',
      'Μπανάνες, σε υψόμετρο.',
      WHEELS,
    ),
    Animal(
      'horse',
      'Άλογο κούρσας',
      'Patata equus',
      'Στην προπόνηση χασμουριέται. Στην αφετηρία δεν κρατιέται.',
      'Μακαρόνια, το βράδυ πριν από τον αγώνα.',
      FOOT,
    ),
    Animal(
      'husky',
      'Χάσκι',
      'Patata glacialis',
      'Μπαίνει μπροστά και κόβει τον αέρα για όλους.',
      'Αέρα. Πολύ αέρα.',
      WHEELS,
    ),
    Animal(
      'phoenix',
      'Φοίνικας',
      'Patata phoenix',
      'Έσβησε για λίγο. Μετά άναψε για τα καλά.',
      'Καυτερά. Για τη φλόγα.',
    ),
    Animal(
      'foal',
      'Πουλάρι',
      'Patata juvenis',
      'Μόλις άνοιξε ο στάβλος. Κράτα το καπέλο σου.',
      'Πρωινό. Και δεύτερο πρωινό.',
    ),
    Animal(
      'centaur',
      'Κένταυρος',
      'Patata centaurus',
      'Από τη μέση και πάνω, δρομέας. Από τη μέση και κάτω, ποδήλατο.',
      'Πρωινό για δύο.',
      BOTH,
    ),
    Animal(
      'antelope',
      'Αντιλόπη',
      'Patata volans',
      'Δεν τρέχει. Πετάει χαμηλά.',
      'Καρπούζι, στη σκιά.',
      FOOT,
    ),
    Animal(
      'cheetah',
      'Τσίτα',
      'Patata velox',
      'Το πρώτο χιλιόμετρο δεν το είδε κανείς.',
      'Ό,τι προλάβει. Τα προλαβαίνει όλα.',
      FOOT,
    ),
    Animal(
      'swallow',
      'Χελιδόνι',
      'Patata migrans',
      'Πάει για καφέ και γυρίζει την άλλη άνοιξη.',
      'Κουλούρι, σε άλλη πόλη κάθε φορά.',
      WHEELS,
    ),
    Animal(
      'fox',
      'Αλεπού',
      'Patata vulpes',
      'Τα μισά χιλιόμετρα, οι ίδιοι χρόνοι.',
      'Τα κουλούρια των άλλων.',
      FOOT,
    ),
    Animal(
      'octopus',
      'Χταπόδι',
      'Patata octopus',
      'Οχτώ παπούτσια, και όλα με δεμένα κορδόνια.',
      'Οχτώ μπανάνες, μία σε κάθε χέρι.',
    ),
    Animal(
      'dragon',
      'Δράκος',
      'Patata draco',
      'Φυλάει έναν θησαυρό και δεν τον δίνει σε κανέναν.',
      'Παλιές φωτογραφίες από τερματισμούς.',
    ),
    Animal(
      'tortoise',
      'Χελώνα',
      'Patata testudo',
      'Τον λαγό τον κέρδισε. Το θυμάται ακόμα.',
      'Ό,τι άφησε ο λαγός.',
    ),
    Animal(
      'hedgehog',
      'Σκαντζόχοιρος',
      'Patata caerulea',
      'Μπλε παπούτσια, μεγάλα όνειρα.',
      'Μήλα, και ένα χιλιόμετρο πριν από το πρωινό.',
    ),
  )
}
EGG = Animal(
  'egg', 'Αυγό', 'Patata incognita', 'Κάτι θα βγει από εδώ. Κανείς δεν ξέρει τι.', 'Ησυχία.'
)


###############################################################################
# Which one
###############################################################################
# How true it is (fit), and what makes it true: a text with its values, as in coach.Note.
Claim = collections.namedtuple('Claim', 'fit animal text values')

TOP = 95  # as true as it gets
LEAST = 29  # what somebody is only on the way to: less than what is true of everybody
ON_ITS_SIDE = 10  # more, for an animal of the ground or of the wheels that they are on the most
FAR_ON_FOOT, FAR_ON_WHEELS = 50000, 150000  # metres at once
HIGH = coach.HIGH  # metres up in one ride
RACES = 2  # records with a number on the chest
QUICK_FORTY = 70 * 60  # seconds for 40 km on wheels
SHORT = 2.5  # levels that one kilometre is worth more than anything longer
GOOD = 45  # the coach.level() of somebody who isn't here for the coffee
LAZY = 10000  # km in all: with so few, the times come from somewhere else
OLD, SLEPT = 10, 5  # years: of a record, and between one and the next
NEW_ONES, MOSTLY = 3, 0.6  # records of the last two years, and how many of all of them
YEAR = 365.2425


def _best(athlete):
  """(how good, the record) of the best of the runs that say it, None without one."""
  worth = [
    (coach.level(LENGTHS[type_id], athlete.records[type_id].value), type_id)
    for type_id in TIMED
    if type_id in athlete.records
  ]
  return max(worth, default=None)


def _on_the_way(part, fit):
  """The fit of a claim, with part of what it asks for: 1 or more is all of it. Whoever isn't
  there yet has it for when everything else is gone, the closer the better."""
  return fit if part >= 1 else LEAST * max(part, 0)


def _far(athlete, type_id):
  """How far they went at once, 0 when nothing says it."""
  record = athlete.records.get(type_id)
  return record.value if record else 0


def _dates(athlete):
  return sorted(record.date for record in athlete.records.values() if record.date)


def _shown(type_id, athlete):
  return {'what': NAMES[type_id], 'shown': Measure(type_id, athlete.records[type_id].value)}


def _of_foot(athlete):
  far = _far(athlete, FAR_RUN)
  if far:
    fit = _on_the_way(far / FAR_ON_FOOT, 60 + (far - FAR_ON_FOOT) / 1150)
    yield fit, 'wolf', '{shown} με τα πόδια, σε μία έξοδο.', _shown(FAR_RUN, athlete)
  races = sum(record.race for record in athlete.records.values())
  if races >= RACES:
    yield 58 + 6 * races, 'horse', '{n} ρεκόρ με νούμερο στο στήθος.', {'n': races}
  best = _best(athlete)
  if best:
    worth, type_id = best
    fit = _on_the_way(worth / GOOD, 5 * worth - 190)
    yield fit, 'antelope', '{what} σε {shown}.', _shown(type_id, athlete)
    if worth >= GOOD and athlete.km and athlete.km <= LAZY:
      text = '{what} σε {shown}, με {km} χλμ. όλα κι όλα.'
      yield 70, 'fox', text, _shown(type_id, athlete) | {'km': athlete.km}
  sprint = athlete.records.get(KM)
  if sprint:
    more = coach.level(LENGTHS[KM], sprint.value) - best[0] if best else 0
    fit = _on_the_way(more / SHORT, min(56 + 3 * more, 80))
    yield fit, 'cheetah', 'Ένα χιλιόμετρο σε {shown}.', _shown(KM, athlete)


def _of_wheels(athlete):
  climb = _far(athlete, CLIMB)
  if climb:
    fit = _on_the_way(climb / HIGH, 60 + (climb - HIGH) / 64)
    yield fit, 'eagle', '{shown} ανάβαση σε μία βόλτα.', _shown(CLIMB, athlete)
  forty = athlete.records.get(FORTY_K)
  if forty:
    fit = _on_the_way(QUICK_FORTY / forty.value, 60 + (QUICK_FORTY - forty.value) / 30)
    yield fit, 'husky', '40 χλμ. ποδήλατο σε {shown}.', _shown(FORTY_K, athlete)
  far = _far(athlete, FAR_RIDE)
  if far:
    fit = _on_the_way(far / FAR_ON_WHEELS, 60 + (far - FAR_ON_WHEELS) / 5000)
    yield fit, 'swallow', '{shown} με το ποδήλατο, σε μία βόλτα.', _shown(FAR_RIDE, athlete)


def _of_both(athlete):
  run, ride = _far(athlete, FAR_RUN), _far(athlete, FAR_RIDE)
  if run and ride:
    values = {'run': Measure(FAR_RUN, run), 'ride': Measure(FAR_RIDE, ride)}
    fit = _on_the_way(min(run / LENGTHS[MARATHON], ride / FAR_ON_WHEELS), 78)
    yield fit, 'centaur', '{run} με τα πόδια και {ride} με το ποδήλατο.', values
  if len(athlete.records) == len(garmin_club.TYPE_IDS):
    text = 'Και τα {n} ρεκόρ. Δεν λείπει κανένα.'
    yield 70, 'octopus', text, {'n': len(athlete.records)}
  if athlete.log and athlete.log.climb >= coach.STEEP:
    text = '{climb} μ. ανάβαση σε κάθε χιλιόμετρο, τα δύο τελευταία χρόνια.'
    yield TOP, 'goat', text, {'climb': round(athlete.log.climb)}


def _of_time(athlete, today):
  dates = _dates(athlete)
  if not dates:
    return
  # The longest sleep, once something came after it.
  gaps = [((after - before).days / YEAR, after) for before, after in itertools.pairwise(dates)]
  years, woke = max(gaps, default=(0, None))
  since = sum(when >= woke for when in dates) if woke else 0
  if years >= SLEPT and since >= 2:
    text = '{years} χρόνια χωρίς ρεκόρ, και μετά {n} καινούργια.'
    yield min(60 + 2 * int(years), 90), 'phoenix', text, {'years': int(years), 'n': since}
  new = sum(when >= today - coach.FRESH for when in dates)
  if new >= NEW_ONES and new >= MOSTLY * len(athlete.records):
    text = '{n} από τα {all} ρεκόρ είναι των δύο τελευταίων χρόνων.'
    fit = 50 + 40 * new / len(athlete.records)
    yield fit, 'foal', text, {'n': new, 'all': len(athlete.records)}
  age = int((today - dates[0]).days / YEAR)
  type_id = next(key for key, record in athlete.records.items() if record.date == dates[0])
  text = '{what}: {shown}, από το {year}.'
  if type_id in LENGTHS:
    text = '{what} σε {shown}, από το {year}.'
  values = _shown(type_id, athlete) | {'year': str(dates[0].year)}
  yield _on_the_way(age / OLD, min(55 + age, 80)), 'dragon', text, values


def _of_everybody(athlete):
  count = len(athlete.records)
  if athlete.km:
    yield 31, 'tortoise', '{km} χλμ. ως τώρα, ένα ένα.', {'km': athlete.km}
  else:
    text = 'Ρεκόρ ως τώρα: {n}. Χωρίς βιασύνη.'
    yield 30, 'tortoise', text, {'n': count}
  yield 30.5, 'hedgehog', 'Ρεκόρ ως τώρα: {n}. Και έρχονται κι άλλα.', {'n': count}


def _of_anybody(athlete, side):
  """Every animal, with the best that there is to say. Those of the other side come last."""
  type_id = (_best(athlete) or (0, next(iter(athlete.records))))[1]
  text = '{what} σε {shown}.' if type_id in LENGTHS else '{what}: {shown}.'
  for key, animal in ANIMALS.items():
    fit = {side: -1, None: -2}.get(animal.side, -3)
    yield fit, key, text, _shown(type_id, athlete)


def claims(athlete, today):
  """Every animal, the one that is the truest of them first. None without a record."""
  if not athlete.records:
    return []
  side = WHEELS if coach.is_rider(athlete) else FOOT
  found = itertools.chain(
    _of_foot(athlete),
    _of_wheels(athlete),
    _of_both(athlete),
    _of_time(athlete, today),
    _of_everybody(athlete),
    _of_anybody(athlete, side),
  )
  rows = {}
  for fit, key, text, values in found:
    animal = ANIMALS[key]
    more = ON_ITS_SIDE if animal.side == side and fit > LEAST else 0
    rows.setdefault(key, Claim(min(fit, TOP) + more, animal, text, values))
  return sorted(rows.values(), key=lambda claim: -claim.fit)


def pick(athletes, today):
  """The Claim of each of them, in the same order. None for whoever has no record."""
  heard = [claims(athlete, today) for athlete in athletes]
  picked, taken = [None] * len(heard), collections.Counter()
  waiting = {here for here, found in enumerate(heard) if found}
  while waiting:
    # The fewest that have it already come first, so that a free one beats any other.
    _used, _fit, here, claim = min(
      (
        (taken[claim.animal.key], -claim.fit, here, claim)
        for here in waiting
        for claim in heard[here]
      ),
      key=lambda row: row[:3],
    )
    picked[here] = claim
    taken[claim.animal.key] += 1
    waiting.remove(here)
  return picked


###############################################################################
# The guide
###############################################################################
# more: what to make of it, a text with no values.
Fact = collections.namedtuple('Fact', 'icon name text values more', defaults=('',))

# {what they are (coach.KINDS): where you find them}
LIVES = {
  'trail': 'Βουνό. Μετά την τελευταία πινακίδα, δεξιά.',
  'marathon': 'Άσφαλτος, μετά το τριακοστό χιλιόμετρο.',
  'ultra': 'Όπου τελειώνουν οι χάρτες.',
  'half': 'Παραλίες, ως το εικοστό πρώτο χιλιόμετρο.',
  'runner': 'Πάρκα και πεζοδρόμια.',
  'climber': 'Ανηφόρες με πολλές στροφές.',
  'rider': 'Επαρχιακοί δρόμοι, με καφέ στο τέλος.',
}

# (km an hour, what goes no faster than that): the table of Natural History Magazine (1974), and
# a real roadrunner.
FASTER_THAN = [
  (0, 'Η χελώνα πιάνει 0,3.'),
  (14.5, 'Η κότα πιάνει 14.'),
  (18, 'Το γουρούνι πιάνει 18.'),
  (19.4, 'Ο σκίουρος πιάνει 19.'),
  (24.2, 'Η αγριογαλοπούλα πιάνει 24.'),
  (32.2, 'Το Μπιπ Μπιπ πιάνει 32.'),
  (40.3, 'Ο ελέφαντας πιάνει 40.'),
]

# (km, how far that is), from where the club began, as the crow flies.
AS_FAR_AS = [
  (0, 'Η αρχή είναι το πιο δύσκολο.'),
  (300, 'Όσο από τη Θεσσαλονίκη ως την Αθήνα.'),
  (1860, 'Όσο από τη Θεσσαλονίκη ως το Παρίσι.'),
  (5060, 'Όσο από τη Θεσσαλονίκη ως το Δελχί.'),
  (7700, 'Όσο από τη Θεσσαλονίκη ως τη Νέα Υόρκη.'),
  (9360, 'Όσο από τη Θεσσαλονίκη ως το Τόκιο.'),
  (15450, 'Όσο από τη Θεσσαλονίκη ως το Σίδνεϊ.'),
  (garmin_club.EARTH / 2, 'Ως την άλλη άκρη της Γης. Τώρα γυρίζει.'),
  (garmin_club.EARTH, 'Τον γύρο της Γης τον έκανε. Τώρα τον ξανακάνει.'),
]

# By the month: from December on.
SEASONS = 'Χειμώνας', 'Άνοιξη', 'Καλοκαίρι', 'Φθινόπωρο'
ENOUGH = 4  # records with a date, before they say anything about the season


def _last(steps, value):
  return [text for least, text in steps if value >= least][-1]


def speed(athlete):
  """The fastest they have gone in a record, in km an hour, None without a time."""
  found = [
    LENGTHS[type_id] / record.value * 3.6
    for type_id, record in athlete.records.items()
    if type_id in LENGTHS
  ]
  return max(found, default=None)


def _range(athlete):
  run, ride = coach.furthest(athlete.records), athlete.records.get(FAR_RIDE)
  on_foot = {'run': Measure(FAR_RUN, run)}
  if run and ride:
    values = on_foot | {'ride': Measure(FAR_RIDE, ride.value)}
    return '{run} με τα πόδια, {ride} με το ποδήλατο.', values
  if ride:
    return '{ride} με το ποδήλατο.', {'ride': Measure(FAR_RIDE, ride.value)}
  return ('{run} με τα πόδια.', on_foot) if run else None


def _season(athlete):
  """When most of them came, once there is one that has more than the others."""
  months = [when.month for when in _dates(athlete)]
  if len(months) < ENOUGH:
    return None
  (first, most), *rest = collections.Counter(month % 12 // 3 for month in months).most_common()
  if rest and rest[0][1] == most:
    return 'Όλο τον χρόνο.', {}, 'Χειμερία νάρκη δεν ξέρει.'
  values = {'what': SEASONS[first], 'n': most, 'all': len(months)}
  return '{what}. Τότε βγήκαν {n} από τα {all} ρεκόρ.', values


def _seen(athlete):
  dates = _dates(athlete)
  if not dates:
    return None
  type_id = next(
    key for key, record in reversed(athlete.records.items()) if record.date == dates[-1]
  )
  text = 'Στις {date}. {what}: {shown}.'
  if type_id in LENGTHS:
    text = 'Στις {date}. {what} σε {shown}.'
  return text, _shown(type_id, athlete) | {'date': dates[-1]}


def guide(athlete, animal):
  """What a book would say about it: [Fact], only what is known."""
  kinds = [kind.key for kind in coach.kinds(athlete)]
  fast, km = speed(athlete), athlete.km
  rows = [
    ('geo-alt', 'Πού ζει', (LIVES[kinds[0]], {}) if kinds else None),
    ('egg-fried', 'Τι τρώει', (animal.eats, {})),
    ('arrows', 'Πόσο μακριά πάει', _range(athlete)),
    (
      'speedometer2',
      'Πόσο γρήγορα πάει',
      ('{speed} χλμ. την ώρα.', {'speed': round(fast, 1)}, _last(FASTER_THAN, fast))
      if fast
      else None,
    ),
    (
      'signpost-2',
      'Στο κοντέρ',
      ('{km} χλμ.', {'km': km}, _last(AS_FAR_AS, km)) if km else None,
    ),
    ('calendar3', 'Εποχή', _season(athlete)),
    ('binoculars', 'Τελευταία εμφάνιση', _seen(athlete)),
  ]
  return [Fact(icon, name, *words) for icon, name, words in rows if words]


# Somebody of the crew right in front of them or right behind: seconds apart at a distance.
Rival = collections.namedtuple('Rival', 'type_id member seconds')
CLOSE = 0.08  # of the time: any further apart and they don't even see each other


def rival(boards, member_key):
  """Whoever is the closest to them at any distance with a time, None when nobody is close.
  boards: {club: those of garmin_club.rankings()}, whose rows are the best first."""
  found = []
  for club, some in boards.items():
    for (type_id, *_rest), board in zip(garmin_club.RECORDS[club], some, strict=True):
      if type_id not in LENGTHS:
        continue
      for one, two in itertools.pairwise(board['rows']):
        if member_key in (one['member'].key, two['member'].key):
          other = two if one['member'].key == member_key else one
          apart = two['value'] - one['value']
          found.append((apart / one['value'], type_id, other['member'], apart))
  if not found:
    return None
  part, type_id, member, apart = min(found, key=lambda row: row[:2])
  return Rival(type_id, member, round(apart)) if part <= CLOSE else None
