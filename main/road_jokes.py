"""What the special stories of the page of road.py say: the joke on each and the numbers in
it. road_story.py draws them, and road_life_story.py the ones of what the page says in words
(road_life.py). What the one of the whole page says is in control/road.py.

Every number is worked out from the runs and the rides, so that it stays right as more of
them come in, and a part of the page with nothing to tell has no story. tell() gives one of
them and tell_all() what the page has. Nothing is drawn before its draw().
"""

import collections
import zlib

import garmin_club
import greek
import i18n
import my_runs
import road
import road_life_story
import road_story

from i18n import gettext as _

# spots: the parts of the page that it is about, their ids there. title: what is on it, for
# whoever can't see it. draw: gets the photos of those in `who`, then the pictures of the file
# in `pictures`, that are names of road_life.py or None for no picture, and the name and the
# address that go on top. more: what it changes with, apart from the file of the page and
# their photos.
Story = collections.namedtuple('Story', 'spots title draw who more pictures', defaults=((), '', ()))

MONTHS = 72  # in the barcode of the bill, the latest ones


def mark(text):
  """Something short for `more` that changes with a text that doesn't come with the file, as
  they can change their own lines (road_own.py)."""
  return '%x' % zlib.crc32(text.encode())


def tell(which, data, rider_db, friend, life):
  """One of them, or None. which: a name in STORIES or in WORDS, or the id of a journey. data:
  the file of the page. friend: gives the one who runs next to them, their runs and the last
  day that is in (control/road.py). life: what the page says in words (road_life.tell())."""
  if which in WORDS:
    return WORDS[which](life, rider_db)
  if which in STORIES:
    return STORIES[which](data, rider_db, friend)
  for trips in road.journeys(data['trips'], data['rides']):
    if road.journey_id(trips) == which:
      return journey(data, rider_db, trips)
  return None


def tell_all(data, rider_db, friend, life):
  """{which: Story} of all that there are."""
  told = {which: story(life, rider_db) for which, story in WORDS.items()}
  told |= {which: story(data, rider_db, friend) for which, story in STORIES.items()}
  for trips in road.journeys(data['trips'], data['rides']):
    told[road.journey_id(trips)] = journey(data, rider_db, trips)
  return {which: story for which, story in told.items() if story}


def km(meters):
  return _('{n} χλμ.', n=i18n.format_number(meters / 1000))


def clock(seconds):
  """Hours and minutes: 4:25."""
  return '%d:%02d' % divmod(int(seconds) // 60, 60)


def first_name(user_db):
  return user_db.name.split()[0]


def total(rows, key):
  return sum(row[key] for row in rows)


def days(data, rider_db, friend):
  """The days in a row with a mountain in each."""
  rows = road.mountain_days(data['runs'], data['heights'])
  if not rows:
    return None
  runs, number, lang = [row['run'] for row in rows], i18n.format_number, i18n.get_lang()
  # From Friday, or up to Monday.
  long_weekend = len(rows) == 3 and my_runs.day_of(runs[0]).weekday() in (4, 5)
  weekday = lambda run: i18n.WEEKDAYS[lang][my_runs.day_of(run).weekday()].capitalize()
  draw = lambda photos, **top: road_story.days_story(
    kicker=rows[0]['event'] or _('Στο βουνό'),
    title=[_('{n} μέρες', n=len(rows)), _('{n} βουνά', n=len(rows)), _('2 πόδια')],
    joke=_('Άλλοι το τριήμερο πάνε παραλία.') if long_weekend else _('Το ένα πίσω από το άλλο.'),
    mountains=[
      {
        'name': greek.shown(row['name'], lang),
        'top': '%s %s' % (number(row['top']), _('μ.')),
        'facts': [
          weekday(row['run']),
          '%s · %s' % (km(row['run']['m']), clock(row['run']['s'])),
          '+%s %s' % (number(row['run']['up']), _('μ.')),
        ],
        'road': data['heights'][str(row['run']['id'])],
      }
      for row in rows
    ],
    total=_(
      '{km} χλμ., {up} μέτρα ανηφόρα, {time} ώρες',
      km=number(total(runs, 'm') / 1000),
      up=number(total(runs, 'up')),
      time=clock(total(runs, 's')),
    ),
    **top,
  )
  return Story(['days'], _('{n} μέρες, {n} βουνά', n=len(rows)), draw)


def climb(data, rider_db, friend):
  """All the metres up, once they are more than there are to the space station."""
  up, number = total(data['runs'], 'up') / 1000, i18n.format_number
  if up < road_story.OVER_STATION:
    return None
  draw = lambda photos, **top: road_story.climb_story(
    title=[_('{n} χλμ.', n=number(up)), _('ανηφόρα'), _('Με τα πόδια')],
    says=_('Να φορτίσω λίγο το ρολόι;'),
    up=up,
    marks=[
      (_('Το Έβερεστ'), _('{n} χλμ., κάπου εκεί κάτω', n=number(my_runs.EVEREST / 1000, 1))),
      (_('Εδώ αρχίζει το διάστημα'), _('{n} χλμ.', n=road.SPACE_FROM)),
      (_('Διεθνής Διαστημικός Σταθμός'), _('{n} χλμ.', n=road.STATION)),
    ],
    line=_('{n} τρεξίματα, το ένα πάνω στο άλλο', n=number(len(data['runs']))),
    **top,
  )
  return Story(['climb'], _('{n} μέτρα ανηφόρα με τα πόδια', n=number(up * 1000)), draw)


def journey(data, rider_db, trips):
  """A journey by bike: with a passport from one place to another, or on a board game when it
  ended where it had begun."""
  legs = [road.tell_trip(trip, data['rides'], i18n.get_lang()) for trip in trips]
  days = [day for leg in legs for day in leg['days']]
  spots = ['trip-%s' % leg['first'] for leg in legs]
  if days[0]['start'] == days[-1]['stop'] and len(days) > 1:
    return board(data, trips, days, spots)
  return passport(data, rider_db, trips, days, spots)


def on_map(data, trips):
  """(the route of each day, the land around it) of all of a journey."""
  earth = [road.on_earth(trip, data['rides']) for trip in trips]
  return [route for days, _land in earth for route in days], [
    ring for _days, land in earth for ring in land
  ]


def board(data, trips, days, spots):
  title = [km(total(days, 'm')), _('για να βγει εκεί'), _('που ξεκίνησε')]

  def draw(photos, **top):
    routes, land = on_map(data, trips)
    sides = [side for trip in trips for side in road.day_roads(trip)]
    return road_story.board_story(
      title=title,
      start=days[0]['start'],
      days=[(day['stop'], km(day['m']), side) for day, side in zip(days, sides, strict=True)],
      turn=road.turning_day(routes),
      again=_('Ξαναπαίζουμε;'),
      routes=routes,
      land=land,
      **top,
    )

  return Story(spots, ' '.join(title), draw)


def passport(data, rider_db, trips, days, spots):
  start, end, number = days[0]['start'], days[-1]['stop'], i18n.format_number
  ids = {trip['id'] for trip in trips}
  rides = [ride for ride in data['rides'] if ride['id'] in ids]
  after = road.day_after(trips[-1], data['trips'], data['rides'])
  date_of = lambda day, style: i18n.format_date(my_runs.day_of(day), style)
  # For the machine: in English, without accents nor spaces.
  code = lambda *words: '<<'.join(
    greek.latin(str(word)).upper().replace(' ', '<') for word in words
  )
  day_code = lambda day: my_runs.day_of(day).strftime('%y%m%d')
  draw = lambda photos, **top: road_story.passport_story(
    title=['%s –' % start, end, km(total(days, 'm'))],
    heading=_('Διαβατήριο πατάτας'),
    fields=[
      [(_('Όνομα'), rider_db.name)],
      [
        (_('Όχημα'), _('Ένα ποδήλατο')),
        (_('Καύσιμα'), _('{n} πατάτες', n=number(total(rides, 'kcal') / my_runs.POTATO))),
      ],
      [(_('Σκοπός ταξιδιού'), _('Να δει τι έχει μετά τη στροφή'))],
      [
        (_('Προς δήλωση'), _('2 πόδια')),
        (_('Στη σέλα'), _('{n} ώρες', n=number(total(rides, 's') / 3600))),
      ],
    ],
    code=[
      code('P<POTATO', trips[0]['names'][0][1], trips[-1]['names'][-1][1]),
      code(
        '%dkm' % round(total(days, 'm') / 1000),
        '%ddays' % len(days),
        '%dm up' % total(rides, 'up'),
        day_code(days[0]),
        day_code(days[-1]),
      ),
    ],
    stops=[(day['stop'], date_of(day, 'short'), km(day['m'])) for day in days],
    after=after
    and (
      greek.shown(after['name'], i18n.get_lang()),
      date_of(after, 'short'),
      _('Για ξεκούραση'),
      km(after['m']),
      '+%s %s' % (number(after['up']), _('μ.')),
    ),
    routes=on_map(data, trips)[0],
    photo=photos[0],
    name=rider_db.name,
    signed=first_name(rider_db),
    **top,
  )
  return Story(spots, '%s – %s' % (start, end), draw, who=[rider_db])


def long(data, rider_db, friend):
  """The rides of 200 and more, with the coffee that they are for."""
  by_id = {ride['id']: ride for ride in data['rides']}
  rides = [(by_id[ride_id], route) for ride_id, route in reversed(data['long'])]
  if not rides:
    return None
  number, all_four = i18n.format_number, road.series([ride for ride, _route in rides])
  draw = lambda photos, **top: road_story.card_story(
    title=[km(total([ride for ride, _route in rides], 'm')), _('για έναν'), _('καφέ')],
    heading=_('Κάρτα πιστού πελάτη'),
    status=('Super Randonneur', all_four[0]['at'][:4]) if all_four else None,
    rule=_(
      '{n} βόλτες πάνω από {km} χλμ. και ο καφές κερασμένος',
      n=road_story.places(len(rides)) - 1,
      km=road.LONG_RIDE // 1000,
    ),
    rides=[
      (
        road.lines(route),
        number(ride['m'] / 1000),
        i18n.format_date(my_runs.day_of(ride), 'short'),
      )
      for ride, route in rides
    ],
    gift=_('Δώρο'),
    **top,
  )
  return Story(['long'], _('200 και πάνω, με τη μία'), draw)


def together(data, rider_db, friend):
  """The runs that the two started together, as the rounds of a match: each is for whoever came
  first. Side by side is no round, and one is no match."""
  friend_db, others, until = friend()
  rows = [row for row in road.together(data['runs'], others) if row['first']]
  if len(rows) < 2:
    return None
  wins = sum(row['first'] == 'run' for row in rows)
  losses, name = len(rows) - wins, friend_db.nickname or friend_db.name
  behind = {1: name, -1: first_name(rider_db)}.get((wins > losses) - (wins < losses))
  time = lambda run: garmin_club.format_time(run['s'])
  draw = lambda photos, **top: road_story.ring_story(
    title=[
      _('{n} γύροι', n=len(rows)),
      _('2 γωνίες'),
      _('1 νικητής') if behind else _('κανένας νικητής'),
    ],
    two=[(first_name(rider_db), photos[0]), (name, photos[1])],
    score=(wins, losses),
    rounds=[
      (
        time(row['run']),
        i18n.format_date(my_runs.day_of(row['run']), 'short'),
        time(row['other']),
        ('run', 'other').index(row['first']),
      )
      for row in rows
    ],
    dare=_('Επόμενος γύρος; Όποτε τολμήσει ο {name}.', name=behind)
    if behind
    else _('Ο επόμενος γύρος τα κρίνει όλα.'),
    after=len(rows) + 1,
    **top,
  )
  title = '%s – %s, %d–%d' % (first_name(rider_db), name, wins, losses)
  return Story(['together'], title, draw, who=[rider_db, friend_db], more=until.isoformat())


def crazy(data, rider_db, friend):
  """The bill for all of it, to be paid in potatoes."""

  def draw(photos, **top):
    runs, rides, number = data['runs'], data['rides'], i18n.format_number
    rows = sorted(runs + rides, key=lambda row: row['at'])
    up, nowhere, streak = total(rows, 'up'), road.indoors(rides), my_runs.streak(rows)
    everests, trainer = up / my_runs.EVEREST, number(total(nowhere, 's') / 3600)
    week, *_when = road.best_week(runs)
    months = collections.Counter()
    for row in rows:
      months[row['at'][:7]] += row['m']
    when = [i18n.format_date(my_runs.day_of(row), 'short') for row in (rows[0], rows[-1])]
    lines = [
      (len(runs), _('τρεξίματα', n=len(runs)), km(total(runs, 'm'))),
      (len(rides), _('ποδηλατάδες', n=len(rides)), km(total(rides, 'm'))),
      (everests, _('Έβερεστ', n=number(everests)), '%s %s' % (number(up), _('μ.'))),
      (len(nowhere), _('βόλτες πουθενά', n=len(nowhere)), _('{n} ώρες', n=trainer)),
      (7, _('μέρες τρέξιμο', n=7), _('{n} χλμ.', n=number(week))),
      (streak[0], _('μέρες στη σειρά', n=streak[0]), _('χωρίς ρεπό')),
    ]
    if road.calendar(runs) == road.EVERY_DAY:
      lines.append((road.EVERY_DAY, _('μέρες του χρόνου', n=road.EVERY_DAY), _('όλες')))
    return road_story.bill_story(
      heading=[_('Ταμείο: Πατάτα'), ' – '.join(when)],
      title=[_('Τον λογαριασμό,'), _('παρακαλώ!')],
      rows=[(number(many), what, much) for many, what, much in lines if round(many)],
      total=(_('Σύνολο'), _('{n} πατάτες', n=number(total(rows, 'kcal') / my_runs.POTATO))),
      notes=[
        line.split(': ')
        for line in (_('Πληρωμή: ιδρώτας'), _('Ρέστα: κράμπες'), _('Αλλαγές: δεν γίνονται'))
      ],
      bars=[months[month] for month in sorted(months)][-MONTHS:],
      **top,
    )

  return Story(['crazy'], _('Τα πιο τρελά'), draw)


###############################################################################
# What the page says in words (road_life.py)
###############################################################################
def signed(life, rider_db):
  """Whose words they are, and what they own."""
  return {'name': rider_db.name, 'line': life.get('academy', {}).get('line')}


def today(life, rider_db):
  """The toast of the holidays, or the line of any other day."""
  said = life.get('today')
  if not said:
    return None
  if 'year' in said:
    title, more = ' '.join(said['title']), said['year']
    draw = lambda photos, **top: road_life_story.toast_story(
      figure=photos[0],
      label=said['kicker'],
      title=said['title'],
      says=said.get('short') or said['lines'][0],
      year=said['year'],
      cheers=said['end'],
      **signed(life, rider_db),
      **top,
    )
  else:
    title, more = said['text'], '%s-%s' % (said['day'], mark(said['text']))
    draw = lambda photos, **top: road_life_story.line_story(
      figure=photos[0],
      label=_('Η κουβέντα της ημέρας'),
      day=i18n.format_date(said['day']),
      text=said['text'],
      turn=said['number'],
      **signed(life, rider_db),
      **top,
    )
  return Story(['today'], title, draw, more=more, pictures=[said['picture']])


def in_two(title):
  """A title on two lines, as even as its words let them be."""
  words = title.split()
  cuts = [(' '.join(words[:n]), ' '.join(words[n:])) for n in range(1, len(words))]
  return list(min(cuts, key=lambda lines: max(map(len, lines)))) if cuts else [title]


def steps(life, rider_db):
  """How it all began and what came of it: the first of the steps, the last one and as many in
  between as there is room for."""
  told = life.get('steps')
  if not told or len(told['rows']) < 2:
    return None
  rows, most = told['rows'], len(road_life_story.PLACES)
  if len(rows) > most:
    rows = [rows[round(n * (len(rows) - 1) / (most - 1))] for n in range(most)]
  draw = lambda photos, **top: road_life_story.steps_story(
    figures=photos,
    signs=[str(row['day'].year) if row['day'] else row.get('when') for row in rows],
    title=in_two(told['title']),
    line=told['text'],
    says=told.get('says'),
    **top,
  )
  more = mark(told.get('says') or '')
  return Story(['steps'], told['title'], draw, more=more, pictures=[row['picture'] for row in rows])


def news(life, rider_db):
  """What the papers wrote: the lead story and the first ones after it."""
  told = life.get('news')
  if not told or not told['rows']:
    return None
  rows, years = told['rows'][:4], sorted({row['day'].year for row in told['rows']})

  def draw(photos, brand, link):
    *prints, face = photos
    stories = [
      (
        photo,
        row['title'],
        '%s, %s' % (row['paper'], i18n.format_date(row['day'], 'short' if index else 'long')),
      )
      for index, (photo, row) in enumerate(zip(prints, rows, strict=True))
    ]
    return road_life_story.news_story(
      name=_('Η Πατάτα'),
      motto=_('Επισκόπηση Τύπου'),
      strip=[brand, told['title'], '–'.join(map(str, years[:1] + years[1:][-1:]))],
      lead=stories[0],
      others=stories[1:],
      face=face,
      link=link,
    )

  pictures = [row.get('picture') for row in rows] + [life.get('face')]
  return Story(['news'], '%s: %s' % (told['title'], rows[0]['title']), draw, pictures=pictures)


# By the id of their part of the page, in its order.
WORDS = {'today': today, 'steps': steps, 'news': news}
STORIES = {'climb': climb, 'days': days, 'long': long, 'together': together, 'crazy': crazy}
