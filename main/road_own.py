"""What whoever rides adds to the page of road.py by themselves: photos, and lines in their own
words (Lipis, 2026-12-30: "simple options", and none of them in a hurry).

1. They are asked for one thing at a time and for one a day at most: a photo of a big day that
   has none, or what they would say about a part of the page (asks()). Whatever they answer,
   "later" too, that was it for the day (due()). What they put off comes back after two weeks,
   then after two months, and so on. Nobody counts what is left and nothing waits for it.
2. A photo comes from Google Photos and nobody says where it goes: it finds its day by itself,
   and that is its place on the page. One that doesn't say when it was taken goes to the day
   that they were asked about.
3. A line of theirs takes the place of the one that came with the file, the same in every
   language, because it is what they said.
4. At the end of the page they find all of it, each photo with the way to its place, and can
   take it back.

It is kept apart from the file of the page (road_own_store.py), so that a new file leaves it as
it is. put_together() is where the two meet: the rest of the page doesn't know which is which.
"""

from datetime import date
from datetime import timedelta
import itertools
import re

import greek
import i18n
import my_runs
import road
import road_life
import seasons
import summits

from i18n import gettext as _

REST = timedelta(days=14)  # until what they put off comes back, four times as long every time
LATELY = timedelta(days=60)  # what they did since then is news
LONG_WAY = 100000  # metres: a big day on wheels. On foot it is half a marathon
SCANNED = timedelta(days=30)  # as in control/family.py: it only says when it was saved
MOST = 300  # photos
LETTERS = 200  # of a line: that is a big bubble already

# The keys of the questions: a photo of a day, the first one if they are more, or of the shop,
# and a line for a part of the page, by its id, or one more for the days without a toast. That
# last one never ends.
KEY = re.compile(r'[a-z][a-z0-9-]{0,40}')
DAY, SHOP, SAYS, LINE = 'day-', 'shop', 'says-', 'line'
TRIP = 'trip-'  # how the id of a trip begins, with its first day after it
PARTS = {  # {the id of a part of the page: (its title there, what to ask)}
  'climb': ('Στο βουνό', 'Τι λες στα πόδια σου όταν αρχίζει η ανηφόρα;'),
  'days': ('Στο βουνό', 'Τι έλεγες στον εαυτό σου στο τελευταίο βουνό;'),
  'long': ('200 και πάνω, με τη μία', 'Τι σε κρατάει στη σέλα τόσες ώρες;'),
  'marathons': (
    'Όλοι οι μαραθώνιοι',
    'Τι λες σε κάποιον το βράδυ πριν από τον πρώτο του μαραθώνιο;',
  ),
  'crazy': ('Τα πιο τρελά', 'Τι απαντάς σε όποιον λέει ότι όλα αυτά είναι τρέλα;'),
}


def in_all(text):
  return dict.fromkeys(i18n.LANGUAGES, text)


def day_of(text):
  return date.fromisoformat(text[:10])


def day_in(key, start):
  """The day at the end of a key that starts like that, or None."""
  try:
    return date.fromisoformat(key.removeprefix(start)) if key.startswith(start) else None
  except ValueError:
    return None


def takes_photo(key):
  """Whether that is a question for a photo."""
  return key == SHOP or bool(day_in(key, DAY))


def takes_line(key):
  spot = key.removeprefix(SAYS)
  known = spot in PARTS or spot in ('steps', 'shop') or day_in(spot, TRIP)
  return key == LINE or bool(key != spot and known)


###############################################################################
# On the page
###############################################################################
def put_together(data, own):
  """The file of the page with all of theirs in its place."""
  if not data or not own:
    return data
  life = data.get('life') or {}
  said = {spot: in_all(one['text']) for spot, one in own.get('said', {}).items()}
  says = {spot: text for spot, text in said.items() if spot in PARTS}
  if says:
    life = life | {'says': life.get('says', {}) | says}
  if 'steps' in said and 'steps' in life:
    life = life | {'steps': life['steps'] | {'says': said['steps']}}
  if 'shop' in said and 'shop' in life:
    life = life | {'shop': life['shop'] | {'says': [said['shop']]}}
  tales = {
    day: tale | {'says': said[TRIP + day]}
    for day, tale in life.get('trips', {}).items()
    if TRIP + day in said
  }
  if tales:
    life = life | {'trips': life['trips'] | tales}
  if life.get('lines') and own.get('lines'):
    # Each with one of the drawings that the others have, in turns.
    drawn = [line['picture'] for line in life['lines']]
    more = [
      {'picture': drawn[index % len(drawn)], 'text': in_all(line['text']), 'day': line['day']}
      for index, line in enumerate(own['lines'])
    ]
    life = life | {'lines': life['lines'] + more}
  return data | {'life': life, 'photos': data['photos'] + own.get('photos', [])}


def is_of_shop(photo):
  return photo.get('for') == SHOP


###############################################################################
# What to ask
###############################################################################
def is_big(row, on_wheels):
  """A day that somebody may have taken a picture of. A watch says 21.0 for 21.1."""
  return row['up'] >= road.STEEP or row['m'] >= (LONG_WAY if on_wheels else 0.99 * my_runs.HALF)


def moments(data, today):
  """The big days of the page, the ones to ask for first on top: what is news, and then the
  steps of how it all went (road_life.py), the latest first, or the trips when there are none.
  [{key, title or None, row: the run or the ride, on_wheels, first, last: its days}]"""
  rows = {row['id']: row for row in data['runs'] + data['rides']}
  wheels = {ride['id'] for ride in data['rides']}
  ends = {trip['id']: day_of(trip['days'][-1]['end']) for trip in data['trips']}
  by_day = lambda some: sorted(some, key=lambda row: row['at'], reverse=True)
  news = [row for row in rows.values() if is_big(row, row['id'] in wheels)]
  found = [(None, [row]) for row in by_day(news) if my_runs.day_of(row) >= today - LATELY]
  steps = (data.get('life') or {}).get('steps', {}).get('rows', [])
  for step in reversed(steps):
    found.append((step['title'], [rows[id] for id in step.get('rows', []) if id in rows]))
  if not steps:
    found += [(None, [rows[trip['id']]]) for trip in data['trips'] if trip['id'] in rows]
  told = {}
  for title, some in found:
    if some:
      first = min(map(my_runs.day_of, some))
      last = max(ends.get(row['id'], my_runs.day_of(row)) for row in some)
      key = DAY + first.isoformat()
      one = {'key': key, 'title': title, 'row': some[0], 'first': first, 'last': last}
      one['on_wheels'] = one['row']['id'] in wheels
      told[key] = told.get(key, {}) | one  # a step has a better title than the news
  return list(told.values())


def without_photo(moment, photos):
  return not any(
    photo.get('for') == moment['key']
    or (photo['at'] and moment['first'] <= my_runs.day_of(photo) <= moment['last'])
    for photo in photos
  )


def of_photos(data, today):
  """The questions for a photo of what has none: the news, the shop and how it all went."""

  def ask(moment, text):
    first, last = moment['first'], moment['last']
    # A trip of many days is quicker to find by its month.
    month = '%s %d' % (_(summits.MONTHS[last.month - 1]), last.year)
    when = i18n.format_date(first) if first == last else month
    hint = _('Στο Google Photos ψάξε «{day}».', day=when)
    one = {key: moment[key] for key in ('key', 'title', 'row', 'on_wheels')}
    return dict(one, text=text, day=first, hint=hint)

  waiting = [one for one in moments(data, today) if without_photo(one, data['photos'])]
  is_news = lambda moment: moment['first'] >= today - LATELY
  asked = [ask(one, _('Τράβηξες τίποτα;')) for one in waiting if is_news(one)]
  shop = (data.get('life') or {}).get('shop')
  if shop and not any(map(is_of_shop, data['photos'])):
    text = _('Έχεις μια φωτογραφία από το μαγαζί, με εσένα μέσα;')
    asked.append({'key': SHOP, 'title': in_all(shop['name']), 'text': text})
  then = _('Έχεις καμιά φωτογραφία από τότε;')
  return asked + [ask(one, then) for one in waiting if not is_news(one)]


def of_words(data, own, today):
  """The questions for a line, each with the one that is there now."""
  life, said = data.get('life') or {}, own.get('said', {})
  there = {
    'climb': data['heights'],
    'days': road.mountain_days(data['runs'], data['heights']),
    'long': data['long'],
    'marathons': any(run['m'] >= my_runs.MARATHON for run in data['runs']),
    'crazy': True,
  }
  asked = [
    (spot, in_all(_(title)), _(text), life.get('says', {}).get(spot))
    for spot, (title, text) in PARTS.items()
    if there[spot]
  ]
  if 'steps' in life:
    text = _('Τι θα έλεγες στον εαυτό σου πριν από το πρώτο τρέξιμο;')
    asked.append(('steps', life['steps']['title'], text, life['steps'].get('says')))
  for day, tale in life.get('trips', {}).items():
    text = _('Τόσες μέρες στη σέλα. Τι θυμάσαι πρώτο;')
    asked.append((TRIP + day, tale['title'], text, tale.get('says')))
  if 'shop' in life:
    text = _('Μπαίνει κάποιος και δεν ξέρει τι θέλει. Τι του λες;')
    asked.append(('shop', in_all(life['shop']['name']), text, life['shop']['says'][0]))
  found = [
    {'key': SAYS + spot, 'title': title, 'text': text, 'now': now}
    for spot, title, text, now in asked
    if spot not in said
  ]
  given = own.get('lines', [])
  is_soon = given and today - day_of(given[-1]['day']) < REST
  if life.get('lines') and not is_soon and not seasons.new_year(today):
    text = _('Μια κουβέντα για όποιον δεν έχει όρεξη σήμερα;')
    found.append({'key': LINE, 'title': in_all(_('Η κουβέντα της ημέρας')), 'text': text})
  return found


def asks(data, own, today):
  """All that there is to ask, in the reader's language, a photo and a line in turns:
  [{key, kind: 'photo' or 'words', title, text}]. With a photo of a day its row, whether that was
  on_wheels, its day and a hint, and with a line what is there now. data: put_together()."""
  lang, found = i18n.get_lang(), []
  photos = [dict(one, kind='photo') for one in of_photos(data, today)]
  words = [dict(one, kind='words') for one in of_words(data, own, today)]
  # Not the same as last time.
  turns = (words, photos) if own.get('last', {}).get('kind') == 'photo' else (photos, words)
  for pair in itertools.zip_longest(*turns):
    for one in filter(None, pair):
      title = road_life.in_lang(one['title'], lang) if one['title'] else name_of(one['row'], lang)
      now = road_life.in_lang(one['now'], lang) if one.get('now') else None
      found.append(dict(one, title=title, now=now))
  return found


def name_of(row, lang):
  """What they called it, or how far it was."""
  length = _('{n} χλμ.', n=i18n.format_number(row['m'] / 1000))
  return greek.shown(row['name'], lang) or length


def is_over(own, today):
  """Whether that was it for today."""
  return own.get('last', {}).get('day') == today.isoformat()


def is_put_off(own, today):
  """Whether "later" is what they said today."""
  return any(day == today.isoformat() for day, _times in own.get('later', {}).values())


def due(questions, own, today):
  """The one to ask today, or None. questions: dicts with a key."""
  if is_over(own, today):
    return None

  def rests(key):
    day, times = own.get('later', {}).get(key, (None, 0))
    return times and today - day_of(day) < REST * 4 ** (times - 1)

  return next((one for one in questions if not rests(one['key'])), None)


def given(own, today):
  """The photo or the line that they gave today, None for neither and once it is taken back."""
  spot = own['last'].get('spot') if is_over(own, today) else None
  if spot == 'today':
    lines = [one for one in own.get('lines', []) if one['day'] == today.isoformat()]
    return lines[-1] if lines else None
  photos = {'photo-' + one['id']: one for one in own.get('photos', [])}
  return (photos | own.get('said', {})).get(spot)


###############################################################################
# What they answer
###############################################################################
def answered(own, today, kind=None, spot=None):
  """Nothing more for today. kind: that of the question. spot: the id of what is new on the
  page."""
  return own | {'last': {'day': today.isoformat(), 'kind': kind, 'spot': spot}}


def put_off(own, key, today):
  """Later: {key: [the day, how many times]}."""
  later = own.get('later', {})
  times = later.get(key, [None, 0])[1] + 1
  kind = 'photo' if takes_photo(key) else 'words'
  return answered(own | {'later': later | {key: [today.isoformat(), times]}}, today, kind)


def say(own, key, text, today, new_id):
  """A line of theirs, as the answer to that question."""
  line = {'text': text, 'day': today.isoformat()}
  if key == LINE:
    own, spot = own | {'lines': own.get('lines', []) + [dict(line, id=new_id)]}, 'today'
  else:
    spot = key.removeprefix(SAYS)
    own = own | {'said': own.get('said', {}) | {spot: line}}
  return answered(own, today, 'words', spot)


def minute_of(taken, is_sure, key, today):
  """The `at` of a photo, '' for one that nobody knows the day of. taken: when, and whether the
  hour is known too. is_sure: whether the photo itself says so (google_photos.Photo). key: the
  question that it answers, or ''."""
  if key == SHOP:  # that is its place, whenever it was
    return ''
  at, has_hour = taken
  asked = day_in(key, DAY)
  if at and not is_sure:
    # Google only knows when it was saved. That may have been on the day too.
    near = not asked or timedelta() <= at.date() - asked <= SCANNED
    at = at if near and at.date() < today - SCANNED else None
  if at and has_hour:
    return at.strftime('%Y-%m-%d %H:%M')
  day = at.date() if at else asked
  return '%s 12:00' % day if day else ''


def add_photo(own, photo):
  return own | {'photos': own.get('photos', []) + [photo]}


def take_back(own, what):
  """Without that photo, that line for a part of the page or that one of the others."""
  return own | {
    'photos': [one for one in own.get('photos', []) if one['id'] != what],
    'lines': [one for one in own.get('lines', []) if one['id'] != what],
    'said': {spot: one for spot, one in own.get('said', {}).items() if spot != what},
  }
