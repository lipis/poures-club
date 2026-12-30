"""What a coach makes of the records of somebody who runs or rides (Lipis, 2026-12-30): who is
a marathon runner and who belongs on a mountain, what each of them should go for, and a week.

1. It knows what everybody can see on the pages of the two clubs, and no more: the records,
   when each of them was set, and how far somebody has been in all (garmin_club.py). Only
   those whose whole log anybody can open have a Log too, and it is only that that tells a
   road from a mountain.
2. What they are (kinds) comes from how far they go, on foot and on wheels.
3. What they can do today (Shape) comes from the best of what they ran in the last two years.
   The formula is the one that coaches use, by Jack Daniels and Jimmy Gilbert: what a time is
   worth at one distance, and so what it would be at another. It thinks too well of a
   marathon that nobody has trained for, so that one is a little slower here.
4. The rest is made of that: one goal at a time (goal), a few dry lines (notes), and a week
   with a pace for each day (week). It is a draft. The coach has the last word.

The texts are Greek source text, and none of them says "he" or "she". All of it is pure."""

import collections
from datetime import date
from datetime import timedelta
import itertools
import math

import garmin_club

# The records by the ids of Garmin, as in garmin_club.RECORDS.
FIVE_K, TEN_K, HALF, MARATHON, FAR_RUN = 3, 4, 5, 6, 7
FAR_RIDE, CLIMB, FORTY_K = 8, 9, 11
RUNS = 1, 2, FIVE_K, TEN_K, HALF, MARATHON, FAR_RUN
RIDES = FORTY_K, CLIMB, FAR_RIDE
TIMED = FIVE_K, TEN_K, HALF, MARATHON  # long enough to say what somebody can do
LENGTHS = garmin_club.LENGTHS
KIND_OF = {row[0]: row[3] for rows in garmin_club.RECORDS.values() for row in rows}
NAMES = {row[0]: row[2] for rows in garmin_club.RECORDS.values() for row in rows}

Record = collections.namedtuple('Record', 'value date race', defaults=(None, False))
# The last two years of somebody whose log is open: how many runs and rides, how many metres
# up there are in a kilometre of the runs, and the best Records inside them.
Log = collections.namedtuple('Log', 'runs rides climb bests')
# records: {id: Record}. km: all of it, None when they keep that to themselves.
Athlete = collections.namedtuple('Athlete', 'records km log', defaults=(None, None))

FRESH = timedelta(days=2 * 365)  # an older record says nothing about today
NEW = timedelta(days=60)
OLYMPUS = 2918  # metres


def record_of(row):
  """One of the snapshot (garmin_club.snapshot)."""
  return Record(row['value'], garmin_club.parse_date(row.get('date')), bool(row.get('race')))


def log_of(runs, rides, today):
  """The Log out of all the rows of a page like that of my_runs.py, or None when there is
  nothing new enough in them."""
  since = (today - FRESH).isoformat()
  runs = [run for run in runs if run['at'] >= since]
  rides = [ride for ride in rides if ride['at'] >= since]
  if not runs and not rides:
    return None
  bests = {}
  for run in runs:
    for type_id in TIMED:
      seconds = run['best'].get(str(math.ceil(LENGTHS[type_id])))
      if seconds and (type_id not in bests or seconds < bests[type_id].value):
        bests[type_id] = Record(seconds, date.fromisoformat(run['at'][:10]))
  km = sum(run['m'] for run in runs) / 1000
  climb = sum(run.get('up') or 0 for run in runs) / km if km else 0
  return Log(len(runs), len(rides), climb, bests)


###############################################################################
# What they are
###############################################################################
# icon: of Bootstrap Icons.
Kind = collections.namedtuple('Kind', 'key icon name')
KINDS = {
  kind.key: kind
  for kind in (
    Kind('trail', 'tree', 'Δρομέας βουνού'),
    Kind('marathon', 'award', 'Μαραθωνοδρόμος'),
    Kind('ultra', 'infinity', 'Υπερμαραθωνοδρόμος'),
    Kind('half', 'signpost-split', 'Δρομέας ημιμαραθωνίου'),
    Kind('runner', 'lightning-charge', 'Δρομέας'),
    Kind('climber', 'graph-up-arrow', 'Αναβάτης'),
    Kind('rider', 'bicycle', 'Ποδηλάτης'),
  )
}
ON_WHEELS = 'climber', 'rider'
STEEP = 20  # metres up in every kilometre: nobody finds that many on a road
HIGH = 2500  # metres up in one ride, and it is what they go out for
RUN_STEPS = 1, 21000, 42000, 50000  # metres: each is one step further than the last
RIDE_STEPS = 40000, 100000, 150000, 200000  # less than the first is a ride to the shops


def furthest(records):
  """The most they have run at once, from whichever record says so."""
  known = [LENGTHS[type_id] for type_id in RUNS if type_id in records and type_id in LENGTHS]
  return max([*known, records[FAR_RUN].value if FAR_RUN in records else 0])


def _step(value, steps):
  return sum(value >= step for step in steps)


def _value(records, type_id):
  return records[type_id].value if type_id in records else 0


def _running(athlete):
  """What kinds of a runner, the first one first."""
  records = athlete.records
  far = furthest(records)
  if not far:
    return []
  found = []
  if athlete.log and athlete.log.climb >= STEEP:
    found.append('trail')
  # A marathon that is worth more than anything else they ran is what they are about.
  worth = {
    type_id: level(LENGTHS[type_id], records[type_id].value)
    for type_id in TIMED
    if type_id in records
  }
  if MARATHON in worth and worth[MARATHON] == max(worth.values()):
    found.append('marathon')
  for metres, key in ((50000, 'ultra'), (42000, 'marathon'), (21000, 'half'), (0, 'runner')):
    if far >= metres:
      found.append(key)
      break
  return list(dict.fromkeys(found))


def _riding(records):
  if _value(records, FAR_RIDE) < RIDE_STEPS[0] and FORTY_K not in records:
    return []
  return ['climber' if _value(records, CLIMB) >= HIGH else 'rider']


def kinds(athlete):
  """One or two of KINDS, what they do the most first. Nothing without a record."""
  records = athlete.records
  on_foot, on_wheels = _running(athlete), _riding(records)
  if not on_foot or not on_wheels:
    return [KINDS[key] for key in (on_foot or on_wheels)[:2]]
  run, ride = _step(furthest(records), RUN_STEPS), _step(_value(records, FAR_RIDE), RIDE_STEPS)
  if athlete.log:
    run, ride = athlete.log.runs, athlete.log.rides
  first, second = (on_foot, on_wheels) if run >= ride else (on_wheels, on_foot)
  return [KINDS[first[0]], KINDS[second[0]]]


def is_rider(athlete):
  """Whether it is the wheels first."""
  return next((kind.key for kind in kinds(athlete)), '') in ON_WHEELS


# {the kind: (the text, the record that it comes from)}
WHY = {
  'marathon': ('Μαραθώνιος σε {shown}, το {year}.', MARATHON),
  'ultra': ('{shown} χλμ. σε μία έξοδο, το {year}.', FAR_RUN),
  'half': ('Ημιμαραθώνιος σε {shown}, το {year}.', HALF),
  'climber': ('{shown} μ. ανάβαση σε μία βόλτα, το {year}.', CLIMB),
  'rider': ('{shown} χλμ. σε μία βόλτα, το {year}.', FAR_RIDE),
}

# A record with its unit, for whoever knows how that is written in each language.
Measure = collections.namedtuple('Measure', 'type_id value')
# A text with its blanks: {shown} is the value of a record as it is written, {what} its name.
# advice: what a coach says next to it. type_id: the record it is about, for whoever wants to
# send them a word about it, only when it is a new one.
Note = collections.namedtuple('Note', 'icon text advice values type_id', defaults=(None,))


def why(athlete):
  """(the text, its values) of what says what they are, None without a record."""
  found = kinds(athlete)
  if not found:
    return None
  key, records = found[0].key, athlete.records
  if key == 'trail':
    text = '{climb} μ. ανάβαση σε κάθε χιλιόμετρο, τα δύο τελευταία χρόνια.'
    return text, {'climb': round(athlete.log.climb)}
  text, type_id = WHY.get(key, ('', None))
  if type_id not in records:
    if key in ON_WHEELS:
      return 'Ποδήλατο, από {what} και πάνω.', {'what': NAMES[FORTY_K]}
    return 'Ως {shown} χλμ. τη φορά.', {'shown': _shown(FAR_RUN, furthest(records))}
  return text, _told(type_id, records[type_id])


def _shown(type_id, value):
  """A time as it is written everywhere, or a number for whoever writes it (kilometres with
  one decimal, metres)."""
  kind = KIND_OF[type_id]
  if kind == garmin_club.TIME:
    return garmin_club.format_time(value)
  return round(value / 1000, 1) if kind == garmin_club.DISTANCE else round(value)


def _told(type_id, record, with_unit=False):
  return {
    'what': NAMES[type_id],
    'shown': Measure(type_id, record.value) if with_unit else _shown(type_id, record.value),
    'year': str(record.date.year) if record.date else '–',
  }


###############################################################################
# What they can do today
###############################################################################
# What each kind of running takes of their best, from the same coach. An easy run is a range.
EASY = 0.70, 0.62
STEADY, FAST, QUICK = 0.88, 0.975, 1.07
UNTRAINED = 1.05  # a marathon that a shorter run promises takes so much longer
WORTH_IT = 0.03  # of a record: with less than that, today is no better than it was


def _oxygen(speed):
  """What it takes to run so many metres a minute."""
  return 0.000104 * speed**2 + 0.182258 * speed - 4.6


def _part(minutes):
  """How much of their best somebody can go on with for so long."""
  return (
    0.8 + 0.1894393 * math.exp(-0.012778 * minutes) + 0.2989558 * math.exp(-0.1932605 * minutes)
  )


def level(metres, seconds):
  """What a time is worth, whatever the distance. More is better: 30 for whoever has just
  started, 85 for the best in the world."""
  minutes = seconds / 60
  return _oxygen(metres / minutes) / _part(minutes)


def seconds_for(worth, metres):
  """The other way around: the time that somebody of that level needs. The longer it takes,
  the less it is worth, so it is somewhere in between two guesses."""
  low, high = metres * 0.12, metres * 1.5
  while high - low > 0.05:
    middle = (low + high) / 2
    if level(metres, middle) > worth:
      low = middle
    else:
      high = middle
  return high


def pace(worth, part):
  """Seconds for a kilometre at such a part of their best."""
  a, b, c = 0.000104, 0.182258, -4.6 - worth * part
  return 60000 / ((math.sqrt(b * b - 4 * a * c) - b) / (2 * a))


# worth: their level(). by: the record that says so.
Shape = collections.namedtuple('Shape', 'worth by')


def _is_fresh(record, today):
  return bool(record.date and record.date >= today - FRESH)


def shape(athlete, today):
  """How good they are today, None when nothing new says so."""
  found = []
  for records in (athlete.records, athlete.log.bests if athlete.log else {}):
    for type_id in TIMED:
      if type_id in records and _is_fresh(records[type_id], today):
        found.append(Shape(level(LENGTHS[type_id], records[type_id].value), type_id))
  return max(found, default=None)


def time_today(form, type_id):
  """The seconds that a distance would take them today."""
  seconds = seconds_for(form.worth, LENGTHS[type_id])
  return seconds * UNTRAINED if type_id == MARATHON and form.by != MARATHON else seconds


###############################################################################
# The goal
###############################################################################
def _minutes(*values):
  return [value * 60 for value in values]


# What everybody wants to be under, or over. Only what is left on the way to the next one
# counts.
ROUND = {
  FIVE_K: _minutes(*range(14, 26), 27, 30, 33, 36, 40),
  TEN_K: _minutes(*range(29, 46), 48, 50, 52, 55, 60, 65, 70, 80),
  HALF: _minutes(*range(65, 125, 5), 130, 140, 150, 165, 180),
  MARATHON: _minutes(*range(130, 275, 5), 285, 300, 330, 360),
  FORTY_K: _minutes(*range(50, 95, 5), 100, 110, 120, 150),
  FAR_RUN: [5000, 10000, 15000, 21100, 30000, 42200, 50000, 60000, 80000, 100000, 161000],
  FAR_RIDE: [50000, 100000, 150000, 200000, 300000, 400000, 600000, 1000000],
  CLIMB: [500, 1000, 1500, 2000, 3000, 4000, 5000, 6000, 8849],
}
FURTHER = 5  # one part faster is as much work as so many further
NEAR = 0.01  # of a record: so little is left that it comes before anything else

# why: what makes it the one, as in GOAL_ADVICE. target, now: seconds or metres. today: what
# they would do now, for 'today'.
Goal = collections.namedtuple('Goal', 'why type_id target now today', defaults=(None, None, None))


def is_time(type_id):
  return KIND_OF[type_id] == garmin_club.TIME


def next_round(type_id, value):
  """The next number for somebody who has this one, None for whoever has them all."""
  if is_time(type_id):
    return max((target for target in ROUND[type_id] if target < value), default=None)
  return min((target for target in ROUND[type_id] if target > value), default=None)


def _left(type_id, value, target):
  """How much work it is, as a part of the record."""
  if is_time(type_id):
    return (value - target) / value
  return (target - value) / target / FURTHER


def _nearest(records, types, why):
  """(how much work, the Goal) of the record that needs the least for its next number, or
  (None, None)."""
  found = []
  for type_id in types:
    if type_id in records and type_id in ROUND:
      value = records[type_id].value
      target = next_round(type_id, value)
      if target:
        found.append((_left(type_id, value, target), Goal(why, type_id, target, value)))
  return min(found, default=(None, None), key=lambda pair: pair[0])


def _still_theirs(records, form, today):
  """Those that they could do again now: the new ones, and any other that their shape gives."""
  return {
    type_id: record
    for type_id, record in records.items()
    if _is_fresh(record, today)
    or (form and type_id in TIMED and time_today(form, type_id) <= record.value)
  }


def _promised(records, form):
  """What today says they are good for and haven't done yet: the one furthest behind."""
  found = []
  for type_id in TIMED:
    if type_id in records:
      value, today = records[type_id].value, time_today(form, type_id)
      target = min((one for one in ROUND[type_id] if today <= one < value), default=None)
      if target and (value - today) / value >= WORTH_IT:
        found.append(((value - today) / value, Goal('today', type_id, target, value, today)))
  return max(found)[1] if found else None


def goal(athlete, today):
  """The one thing to go for now, None without a record."""
  records, rides = athlete.records, is_rider(athlete)
  if not records:
    return None
  form = shape(athlete, today)
  theirs = _still_theirs(records, form, today)
  left, one = _nearest(theirs, (*RUNS, *RIDES), 'near')
  if one and left <= NEAR:
    return one
  if rides:
    return _nearest(theirs, RIDES, 'next')[1] or _nearest(records, RIDES, 'next')[1]
  first = {'half': MARATHON, 'runner': HALF}.get(next((kind.key for kind in kinds(athlete)), ''))
  if first:
    return Goal('first', first, now=furthest(records))
  if not form:
    return Goal('test', FIVE_K)
  # How far they go is still theirs, however long ago it was. How fast isn't.
  return (
    _promised(records, form)
    or _nearest(theirs, RUNS, 'next')[1]
    or _nearest(records, (FAR_RUN,), 'next')[1]
    or Goal('test', FIVE_K)
  )


def way(one):
  """How much of the way to it is behind them, out of a hundred: from the last round number to
  the next, and all of it when their legs are there already."""
  if one.why in ('today', 'test'):
    return 100 if one.why == 'today' else 0
  if one.why == 'first':
    return round(100 * one.now / LENGTHS[one.type_id])
  if is_time(one.type_id):
    last = min((step for step in ROUND[one.type_id] if step > one.now), default=one.now * 1.1)
  else:
    last = max((step for step in ROUND[one.type_id] if step <= one.now), default=0)
  return round(100 * (last - one.now) / (last - one.target))


# {why: what the coach says}
GOAL_ADVICE = {
  'near': 'Ένα κορδόνι καλύτερα δεμένο.',
  'today': 'Τα πόδια τα έχει. Λείπει η μέρα.',
  'first': 'Θα πονέσει. Και θα το θυμάται για πάντα.',
  'test': 'Όσο πιο γρήγορα γίνεται. Και γράφουμε τον χρόνο.',
  'next': 'Υπομονή και δουλειά.',
}


def goal_words(one):
  """[(text, values)]: what it is, and where they are with it."""
  now = _shown(one.type_id, one.now) if one.now and is_time(one.type_id) else one.now
  if one.why == 'test':
    return [
      ('Τεστ στα 5 χλμ.', {}),
      ('Τα ρεκόρ είναι παλιά, και δεν λένε πού βρίσκεται σήμερα.', {}),
    ]
  if one.why == 'first':
    title = 'Ο πρώτος μαραθώνιος' if one.type_id == MARATHON else 'Ο πρώτος ημιμαραθώνιος'
    return [(title, {}), ('Το πιο μακρινό ως τώρα: {km} χλμ.', {'km': round(one.now / 1000, 1)})]
  if is_time(one.type_id):
    values = {'what': NAMES[one.type_id], 'target': _shown(one.type_id, one.target)}
    title = ('{what} κάτω από {target}', values)
    if one.why == 'today':
      today = _shown(one.type_id, one.today)
      return [title, ('Έχει {now}. Σήμερα βγαίνει γύρω στα {today}.', {'now': now, 'today': today})]
    seconds = math.floor(one.now - one.target) + 1  # to be under it, not on it
    if seconds < 60:
      text = (
        'Έχει {now}. Λείπει 1 δευτερόλεπτο.'
        if seconds == 1
        else 'Έχει {now}. Λείπουν {n} δευτερόλεπτα.'
      )
      return [title, (text, {'now': now} if seconds == 1 else {'now': now, 'n': seconds})]
    return [
      title,
      ('Έχει {now}. Λείπουν {left}.', {'now': now, 'left': garmin_club.format_time(seconds)}),
    ]
  if one.type_id == CLIMB:
    left = {'now': round(one.now), 'left': round(one.target - one.now)}
    return [
      ('{n} μ. ανάβαση σε μία βόλτα', {'n': one.target}),
      ('Έχει {now} μ. Λείπουν {left}.', left),
    ]
  title = '{km} χλμ. σε μία βόλτα' if one.type_id == FAR_RIDE else '{km} χλμ. σε μία έξοδο'
  km, target = round(one.now / 1000, 1), one.target / 1000
  left = {'now': km, 'left': round(target - km, 1)}
  return [(title, {'km': target}), ('Έχει {now} χλμ. Λείπουν {left}.', left)]


###############################################################################
# What the numbers say
###############################################################################
APART = 2.5  # levels between the short and the long, and one of them is better
SCHOOL, GROWN = 8, 18  # years of a record
MOST_NOTES = 6
SHOWN_OFF = 60000  # metres on foot at once


def _new(athlete, today):
  since = today - NEW
  new = [
    (record.date, type_id)
    for type_id, record in athlete.records.items()
    if record.date and since <= record.date <= today
  ]
  if new:
    _when, type_id = max(new)
    record = athlete.records[type_id]
    values = _told(type_id, record, with_unit=True) | {'date': record.date}
    text, advice = (
      'Καινούργιο ρεκόρ στις {date}. {what}: {shown}.',
      'Είναι σε φόρμα. Μην πειράξεις τίποτα.',
    )
    yield Note('stars', text, advice, values, type_id)


def _balance(athlete, today):
  """Short against long, by what each is worth, out of the records that are new enough: with
  an old one it would be somebody else, ten years younger."""
  worth = {
    type_id: level(LENGTHS[type_id], record.value)
    for type_id, record in athlete.records.items()
    if type_id in TIMED and _is_fresh(record, today)
  }
  short = [worth[type_id] for type_id in (FIVE_K, TEN_K) if type_id in worth]
  far = [worth[type_id] for type_id in (HALF, MARATHON) if type_id in worth]
  if not short or not far:
    return
  if max(short) - max(far) >= APART:
    yield Note(
      'speedometer2',
      'Στα μικρά πάει καλύτερα απ’ όσο στα μεγάλα.',
      'Λείπουν τα μακρινά. Κυριακή πρωί, χωρίς κινητό.',
      {},
    )
  elif max(far) - max(short) >= APART:
    yield Note(
      'fuel-pump',
      'Όσο μακραίνει ο δρόμος, τόσο καλύτερα πάει.',
      'Ντίζελ. Μια φορά τη βδομάδα ταχύτητες, να μη σκουριάσει.',
      {},
    )


def _missing(athlete):
  far, rides = furthest(athlete.records), _riding(athlete.records)
  if not far:
    yield Note('eyeglasses', 'Τρέξιμο δεν έχει.', 'Παπούτσια έχει; Δέκα λεπτά και βλέπουμε.', {})
  elif far < 21000:
    yield Note('eyeglasses', 'Ημιμαραθώνιο δεν έχει.', 'Δώδεκα βδομάδες και το ξανασυζητάμε.', {})
  elif far < 42000:
    yield Note('eyeglasses', 'Μαραθώνιο δεν έχει.', 'Ακόμα.', {})
  if far >= 42000 and not rides:
    advice = 'Μία Κυριακή στις δύο ρόδες. Τα γόνατα θα πουν ευχαριστώ.'
    yield Note('bicycle', 'Ποδήλατο δεν έχει.', advice, {})


def _age(athlete, today):
  """The oldest record, once it is old enough for a joke."""
  dated = [(record.date, type_id) for type_id, record in athlete.records.items() if record.date]
  if not dated:
    return
  when, type_id = min(dated)
  years = (today - when).days // 365.2425
  if years < SCHOOL:
    return
  text = '{what}: {shown}, από το {year}.'
  advice = 'Το ρεκόρ πάει ήδη σχολείο. Καιρός για καινούργιο.'
  if years >= GROWN:
    advice = 'Το ρεκόρ ενηλικιώθηκε. Ώρα να φύγει από το σπίτι.'
  yield Note(
    'hourglass-split', text, advice, _told(type_id, athlete.records[type_id], with_unit=True)
  )


def _big(athlete):
  far, climb = furthest(athlete.records), _value(athlete.records, CLIMB)
  if far >= SHOWN_OFF:
    text = '{km} χλμ. με τα πόδια, σε μία έξοδο.'
    yield Note('trophy', text, 'Με τέτοιο κεφάλι δεν μαλώνεις.', {'km': round(far / 1000, 1)})
  if climb > OLYMPUS:
    yield Note(
      'graph-up-arrow',
      '{n} μ. ανάβαση σε μία βόλτα. Ο Όλυμπος έχει {top}.',
      'Του ζητάμε συγγνώμη.',
      {'n': round(climb), 'top': OLYMPUS},
    )


def _raced(athlete):
  races = sum(record.race for record in athlete.records.values())
  if races:
    text = 'Ρεκόρ που βγήκαν σε κούρσα: {n}.'
    yield Note('flag', text, 'Ο αγώνας είναι η γιορτή. Η δουλειά έγινε πριν.', {'n': races})


def _counter(athlete):
  if not athlete.km:
    return
  if athlete.km >= garmin_club.EARTH:
    text, advice = '{km} χλμ. στο κοντέρ.', 'Τον γύρο της Γης τον έκανε. Τώρα τον ξανακάνει.'
    yield Note('globe-europe-africa', text, advice, {'km': athlete.km})
  else:
    text = '{km} χλμ. στο κοντέρ. Για τον γύρο της Γης λείπουν {left}.'
    values = {'km': athlete.km, 'left': garmin_club.EARTH - athlete.km}
    yield Note('globe-europe-africa', text, 'Σιγά σιγά.', values)


def notes(athlete, today):
  """What there is to do first, then what to know."""
  if not athlete.records:
    return []
  found = [
    *_new(athlete, today),
    *_balance(athlete, today),
    *_missing(athlete),
    *_big(athlete),
    *_age(athlete, today),
    *_raced(athlete),
    *_counter(athlete),
  ]
  return found[:MOST_NOTES]


###############################################################################
# The week
###############################################################################
# day: as date.weekday(). In the values a pace is in seconds for a kilometre.
Session = collections.namedtuple('Session', 'day icon name text values')
TUESDAY, THURSDAY, SATURDAY, SUNDAY = 1, 3, 5, 6
LONG_RUN, LONG_RIDE = 0.7, 0.6  # of the most they have done at once
LONGEST_RUN = 150 * 60  # seconds: more than that on a Sunday does no good
START_AGAIN = 14  # km, for whoever has nothing but old records
LONGEST_RIDE = 150  # km


def _long_run(athlete, form):
  """Kilometres."""
  most = LONGEST_RUN / pace(form.worth, sum(EASY) / 2) if form else START_AGAIN
  return max(round(min(LONG_RUN * furthest(athlete.records) / 1000, most, 30)), 3)


def _easy_run(athlete):
  return round(min(max(0.35 * furthest(athlete.records) / 1000, 4), 10))


def _easy(form):
  return {'from': pace(form.worth, EASY[0]), 'to': pace(form.worth, EASY[1])}


def _run_week(athlete, form):
  key = next(kind.key for kind in kinds(athlete) if kind.key not in ON_WHEELS)
  if not form:
    yield Session(TUESDAY, 'cup-hot', 'Χαλαρά', '40′ χαλαρά. Να μπορείς να πεις ανέκδοτο.', {})
    text = '30′ χαλαρά και στο τέλος 6 φορές 20″ με ανοιχτό βήμα.'
    yield Session(THURSDAY, 'cup-hot', 'Χαλαρά', text, {})
    text = '5 χλμ. όσο πιο γρήγορα γίνεται. Γράψε τον χρόνο.'
    yield Session(SATURDAY, 'stopwatch', 'Τεστ', text, {})
  else:
    fast = {'pace': pace(form.worth, FAST)}
    if key == 'trail':
      text, fast = '8 × 2′ ανηφόρα δυνατά. Η κατηφόρα είναι για ανάσα.', {}
    elif key == 'half':
      text = '6 × 800 μ. στα {pace}, 2′ χαλαρά ανάμεσα.'
    elif key == 'runner':
      text = '8 × 400 μ. στα {pace}, άλλα τόσα χαλαρά ανάμεσα.'
      fast = {'pace': pace(form.worth, QUICK)}
    else:
      text = '5 × 1000 μ. στα {pace}, 3′ χαλαρά ανάμεσα.'
    yield Session(TUESDAY, 'lightning-charge', 'Ταχύτητες', text, fast)
    text = '20′ στα {pace}, με 10′ χαλαρά πριν και μετά.'
    yield Session(THURSDAY, 'speedometer2', 'Ρυθμός', text, {'pace': pace(form.worth, STEADY)})
    text = '{km} χλμ. στα {from}–{to}. Να μπορείς να πεις ανέκδοτο.'
    yield Session(SATURDAY, 'cup-hot', 'Χαλαρά', text, _easy(form) | {'km': _easy_run(athlete)})
  km = _long_run(athlete, form)
  if key == 'trail':
    text = 'Δυόμισι ώρες στο βουνό, με παρέα. Πάνω περπατάμε, κάτω τραγουδάμε.'
    yield Session(SUNDAY, 'tree', 'Βουνό', text, {})
  elif form:
    text = '{km} χλμ. στα {from}–{to}. Το κινητό μένει στην τσέπη.'
    yield Session(SUNDAY, 'signpost-2', 'Μακρινό', text, _easy(form) | {'km': km})
  else:
    yield Session(
      SUNDAY, 'signpost-2', 'Μακρινό', '{km} χλμ. χαλαρά. Το κινητό μένει στην τσέπη.', {'km': km}
    )


def _tens(km):
  return 10 * round(km / 10)


def _long_ride(records):
  km = LONG_RIDE * max(_value(records, FAR_RIDE) / 1000, 40)
  return _tens(min(km, LONGEST_RIDE))


def _ride_week(athlete):
  name, text = 'Ταχύτητες', '5 × 4′ δυνατά, 4′ χαλαρά ανάμεσα.'
  if kinds(athlete)[0].key == 'climber':
    name, text = 'Ανηφόρες', '5 × 5′ ανηφόρα δυνατά. Η κατηφόρα είναι για ανάσα.'
  yield Session(TUESDAY, 'lightning-charge', name, text, {})
  yield Session(THURSDAY, 'speedometer2', 'Ρυθμός', '2 × 20′ εκεί που κόβεται η κουβέντα.', {})
  yield Session(SATURDAY, 'cup-hot', 'Χαλαρά', 'Μία ώρα χαλαρά, με στάση για καφέ.', {})
  text = '{km} χλμ. με παρέα. Μπροστά μπαίνουμε όλοι, με τη σειρά.'
  yield Session(SUNDAY, 'signpost-2', 'Μακρινό', text, {'km': _long_ride(athlete.records)})


def week(athlete, today):
  """Four days of work. Whoever does both has the other one on the easy day."""
  if not athlete.records:
    return []
  if is_rider(athlete):
    days = list(_ride_week(athlete))
    if furthest(athlete.records):
      text = '{km} χλμ. τρέξιμο, χαλαρά. Για αλλαγή.'
      values = {'km': _easy_run(athlete)}
      days[2] = Session(SATURDAY, 'cup-hot', 'Χαλαρά', text, values)
    return days
  days = list(_run_week(athlete, shape(athlete, today)))
  if days[2].icon == 'cup-hot' and _riding(athlete.records):
    text = '{km} χλμ. ποδήλατο, χαλαρά. Τα γόνατα ξεκουράζονται.'
    km = max(_tens(min(0.3 * _value(athlete.records, FAR_RIDE) / 1000, 50)), 20)
    days[2] = Session(SATURDAY, 'cup-hot', 'Χαλαρά', text, {'km': km})
  return days


###############################################################################
# All of them together
###############################################################################
Derby = collections.namedtuple('Derby', 'type_id one two')  # two rows of a board
SAME_LINE = 0.05  # of the time: any further apart and they would only meet at the start


def derby(boards):
  """The two who are the closest to each other at one distance, for the same start line, or
  None. boards: {club: those of garmin_club.rankings()}, whose rows are the best first."""
  found = []
  for club, some in boards.items():
    for (type_id, *_rest), board in zip(garmin_club.RECORDS[club], some, strict=True):
      if type_id in (*TIMED, FORTY_K):
        for one, two in itertools.pairwise(board['rows']):
          apart = (two['value'] - one['value']) / one['value']
          if apart <= SAME_LINE:
            found.append((apart, type_id, one, two))
  if not found:
    return None
  _apart, type_id, one, two = min(found, key=lambda row: row[:2])
  return Derby(type_id, one, two)


# What the coach says today, by date.weekday().
OF_THE_DAY = [
  'Δευτέρα. Τα πόδια θυμούνται ακόμα την Κυριακή.',
  'Τρίτη. Ταχύτητες. Κανείς δεν τις αγαπάει, όλοι τις χρειάζονται.',
  'Τετάρτη. Το χαλαρό είναι χαλαρό. Μην κάνεις τον Kipchoge.',
  'Πέμπτη. Δικαιολογίες ως τις έξι, μετά προπόνηση.',
  'Παρασκευή. Ξεκούραση. Κι αυτή προπόνηση είναι.',
  'Σάββατο. Πρώτα τα κορδόνια, μετά το ρολόι.',
  'Κυριακή. Το μακρινό δεν τρέχεται μόνο του.',
]
