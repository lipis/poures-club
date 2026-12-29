"""The page of whoever always knows where to eat, hidden like the others (secret_pages.py):
a table at a taverna, from the order to the bill.

All of it comes in one file, which the page takes and keeps in the datastore
(control/foodie.py). They are a guide on Google Maps, so what is in it is there for
everybody to read: the places they have been to, with their stars and their words, the
photos of theirs that most people have seen, and how much of everything they have sent.
The plates on the table are cut out of their photos. clean() has all that is in it.

The page has what most people have looked at (most_read()), makes a menu of the places
(menu()), writes on a napkin those that they won't go back to (never()), answers where to
eat tonight (near()), puts a stain on the maps of its paper for every place (stains()) and
has a receipt for every year (receipts()), with the tennis of that year on it too: those
are the only numbers here that the site knows by itself. A file may also have a photo of
them at the stove (_cook()): what they hold in it falls on the dish with a tap.

The board (board()) changes by itself: every Monday it has two others of their favourites
in town, and it knows the days when everybody eats the same."""

import collections
from datetime import date
from datetime import timedelta
import hashlib
import math
import re
import urllib.parse

import band
import my_runs
import summit_cities

FOODIE = 'geo'

LANGS = ('el', 'en', 'es', 'da')
# ask, title and story are the order at the top. review is what we say about them, by whom,
# and home a word about what they cook themselves.
WORDS = ('ask', 'title', 'story', 'review', 'by', 'home')

# The menu, in its order. The last ones aren't for eating.
KINDS = {
  'fish': 'Ψάρι και θαλασσινά',
  'grill': 'Στα κάρβουνα',
  'table': 'Ταβέρνες και εστιατόρια',
  'world': 'Από άλλες κουζίνες',
  'sweet': 'Καφές και γλυκό',
  'drink': 'Ποτό',
  'sleep': 'Ύπνος',
  'walk': 'Για βόλτα',
  'other': 'Και ό,τι άλλο χρειαστείς',
}
FOOD = ('fish', 'grill', 'table', 'world')
OUT = (*FOOD, 'sweet', 'drink')  # what a night out is made of

# What they have sent to the maps, in the order of the bill. A file may have fewer.
COUNTS = {
  'reviews': 'κριτικές',
  'ratings': 'βαθμολογίες',
  'photos': 'φωτογραφίες',
  'videos': 'βίντεο',
  'answers': 'απαντήσεις σε ερωτήσεις',
  'edits': 'διορθώσεις στον χάρτη',
  'places': 'μέρη που δεν είχε ο χάρτης',
  'questions': 'απορίες άλλων, λυμένες',
  'reports': 'προειδοποιήσεις στον δρόμο',
}

# What the board says under the two of the week, one after the other. _feasts() has more.
SAYS = (
  'Πείτε ότι σας έστειλε ο {name}.',
  'Η δίαιτα, από Δευτέρα.',
  'Ο νικητής κερνάει.',
  'Μην το πείτε παραπέρα, δεν θα βρίσκουμε τραπέζι.',
  'Πρώτα η φωτογραφία, μετά το πιρούνι.',
  'Όποιος προλάβει, κλείνει τραπέζι.',
  'Το ένα για μεσημέρι, το άλλο για βράδυ.',
  'Να πάτε νηστικοί.',
  'Αν δεν μπορείτε να διαλέξετε, πηγαίνετε και στα δύο.',
  'Μετά το τένις, όχι πριν.',
  'Κρατήστε χώρο για γλυκό.',
  'Για να μη λέτε ότι δεν ξέρατε πού να πάτε.',
)

# Where each level of a Local Guide starts, in points, from the first one to the last
# (support.google.com/maps/answer/6225851, December 2026).
LEVELS = (0, 15, 75, 250, 500, 1500, 5000, 15000, 50000, 100000)

NEAR = 40  # km from home, for tonight
TOWN = 15  # and for the board of the week
LATEST = 17  # of their favourites in town take turns on it
MONDAY = date(2026, 12, 28)  # the first week of the board
LUCK = 8964  # another number, another order
SUMMER = ('καλοκαίρι', 'summer')
OFTEN = 4  # days at the same place
TOP = 10  # photos that most people have seen. A file may have more, for the receipts.
READ = 5  # as many of what they wrote
SHOWN = 4  # of a kind on the menu. The others that have words or a photo come with a tap.
MANY = 50  # places with stars. Before that, how many have five may be luck.
BAD = 2  # stars, or fewer: they didn't like it there
LINES = 30  # of the receipt of a year
FEW = 10  # as many lines have room for the town too
CLOSE = 5  # % of the width of a map: places nearer than that are in one stain
WIDE = 2  # degrees from its west to its east: on such a map a stain has the name of a town
SHEETS = (236, 480)  # px, how wide a map is on the narrowest phone and on a desk
LETTER, LINE = 7, 18  # px of the names on it
SMALLEST = 24  # px, of a stain
EARTH = 6371  # km
A_LIFETIME = 100 * 365  # days

PICTURES = {'plate': 'webp', 'map': 'svg'}  # by the start of their name, the rest are JPEGs


def can_add(user_db):
  """Who adds the file: the one who made the page."""
  return my_runs.is_owner(user_db)


###############################################################################
# The file
###############################################################################
def _day(value):
  return date.fromisoformat(value).isoformat()


def _link(value):
  if not str(value).startswith('https://'):
    raise ValueError('Not a link')
  return band.text_of(value)


def _spot(value):
  lat, lon = map(float, value)
  if not (-90 <= lat <= 90 and -180 <= lon <= 180):
    raise ValueError('Not on the earth')
  return [lat, lon]


def _towns(rows):
  """{a town: {language: its name there}}, for those who read the page in another one. A
  file may be without them, or without some: a town is then called what it is in Greek."""
  return {band.text_of(town, 80): band.in_langs(said, 80) for town, said in rows.items()}


def _place(row, whats):
  """{name, where, kind, what, spot, id, stars, days, text, views, sure, alone, picture}.
  where is the town and what the kind of place it is, one of whats. stars: 0 when there are
  only photos of it. days: all that they sent something from there, the first one first.
  views: how many times what they wrote was looked at. sure: they write that they recommend
  it without a second thought. alone: nobody else has written about it."""
  if row['kind'] not in KINDS or row['what'] not in whats:
    raise ValueError('No such kind')
  stars, days = int(row.get('stars') or 0), sorted({_day(day) for day in row['days']})
  if not 0 <= stars <= 5 or not days:
    raise ValueError('No such stars, or no day')
  return {
    'name': band.text_of(row['name']),
    'where': str(row.get('where') or '')[:80],
    'kind': row['kind'],
    'what': row['what'],
    'spot': _spot(row['spot']),
    'id': band.text_of(row['id']),
    'stars': stars,
    'days': days,
    'text': str(row.get('text') or '').strip()[:4000],
    'views': max(0, int(row.get('views') or 0)),
    'sure': bool(row.get('sure')),
    'alone': bool(row.get('alone')),
    'picture': str(row.get('picture') or '')[:40],
  }


def _at(row, places):
  """A picture of a place, which it says by its number in the file: {picture, place}."""
  place = int(row['place'])
  if not 0 <= place < places:
    raise ValueError('No such place')
  return {'picture': band.text_of(row['picture'], 40), 'place': place}


def _photo(row, places):
  """One of the most seen: {picture, place, day, video}."""
  return _at(row, places) | {'day': _day(row['day']), 'video': bool(row.get('video'))}


def _plate(row, places):
  """One on the table: its picture, the place that it is from, and where it stands on a
  wide table and on a tall one, [left, top, width, turn], in % and in degrees."""
  found = _at(row, places)
  for shape in ('wide', 'tall'):
    left, top, width, turn = map(float, row[shape])
    found[shape] = [left, top, width, turn]
  return found


def _map(row):
  """A map of the paper, the closest one first: its picture, its edges in degrees, what it
  is called, and whose the streets on it are, when they ask for that: {name, link}."""
  west, south, east, north = map(float, row['edges'])
  if not (west < east and south < north):
    raise ValueError('No room on the map')
  by = row.get('by')
  return {
    'picture': band.text_of(row['picture'], 40),
    'edges': [west, south, east, north],
    'name': band.in_langs(row['name'], 60),
    'by': {'name': band.text_of(by['name'], 60), 'link': _link(by['link'])} if by else None,
  }


def _cook(row):
  """The photo of them at the stove: its picture, its title, and what it says under it:
  more, for some more of what they hold, and enough. hand is where their hand is on it,
  [x, y], and dish where the food is, [x, y, x, y, tall]: its left end, its right end and
  how tall it looks in between, all in %."""
  hand, dish = [float(at) for at in row['hand']], [float(at) for at in row['dish']]
  (_x, over), (left, start, right, end, _tall) = hand, dish
  if not (all(0 <= at <= 100 for at in hand + dish) and left < right and over < min(start, end)):
    raise ValueError('The hand is not over the dish')
  return {'picture': band.text_of(row['picture'], 40), 'hand': hand, 'dish': dish} | {
    key: band.in_langs(row[key], 60) for key in ('title', 'more', 'enough')
  }


def clean(data):
  """An uploaded file without its pictures, or ValueError. at is the day it was made, since
  the one of the first thing they sent, home where tonight starts from, link their profile,
  seen how many times their photos were looked at, people how many live in Greece, to go
  next to it, and the rest is above. Only towns and cook may be missing."""
  try:
    whats = {str(key)[:60]: band.in_langs(said, 80) for key, said in data['whats'].items()}
    places = [_place(row, whats) for row in data['places']]
    if not set(LANGS) <= set(data['words']):
      raise ValueError('A language is missing')
    found = {
      'at': _day(data['at']),
      'since': _day(data['since']),
      'link': _link(data['link']),
      'home': _spot(data['home']),
      'points': int(data['points']),
      'seen': int(data['seen']),
      'people': int(data['people']),
      'counts': {key: int(data['counts'][key]) for key in COUNTS if data['counts'].get(key)},
      'whats': whats,
      'places': places,
      'top': [_photo(row, len(places)) for row in data['top']],
      'plates': [_plate(row, len(places)) for row in data['plates']],
      'maps': [_map(row) for row in data['maps']],
      'words': {
        lang: {key: band.text_of(data['words'][lang][key], 1000) for key in WORDS} for lang in LANGS
      },
    }
    if data.get('towns'):
      found['towns'] = _towns(data['towns'])
    if data.get('cook'):
      found['cook'] = _cook(data['cook'])
  except (AttributeError, LookupError, TypeError, ValueError) as error:
    raise ValueError('Not a file of a foodie') from error
  if not found['places'] or not found['top'] or found['since'] > found['at']:
    raise ValueError('Nothing to eat')
  return found


def pictures(data):
  """{name: its kind} of the pictures that go with a clean file."""
  names = [row['picture'] for part in ('plates', 'top', 'maps') for row in data[part]]
  names += [place['picture'] for place in data['places'] if place['picture']]
  names += [data['cook']['picture']] if 'cook' in data else []
  return {name: PICTURES.get(name.partition('-')[0], 'jpg') for name in [*names, 'share']}


###############################################################################
# The places
###############################################################################
def link_to(place):
  """The page of a place on the map."""
  asked = {'api': 1, 'query': place['name'], 'query_place_id': place['id']}
  return 'https://www.google.com/maps/search/?' + urllib.parse.urlencode(asked)


def km(one, other):
  """Between two spots, as the crow flies."""
  lat1, lon1, lat2, lon2 = map(math.radians, (*one, *other))
  half = (
    math.sin((lat2 - lat1) / 2) ** 2
    + math.cos(lat1) * math.cos(lat2) * math.sin((lon2 - lon1) / 2) ** 2
  )
  return 2 * EARTH * math.asin(math.sqrt(half))


def says(place):
  """Whether there is something of theirs to read or to see about a place, next to its stars."""
  return bool(place['text'] or place['picture'])


def near(places, home):
  """Where to eat tonight: the numbers of those with food and the most stars, not far from
  home, and with something to say about them. When there are too few of these, any that are
  near, and then anywhere."""
  food = [n for n, place in enumerate(places) if place['kind'] in FOOD and place['stars'] == 5]
  here = [n for n in food if km(places[n]['spot'], home) <= NEAR]
  told = [n for n in here if says(places[n])]
  return next((some for some in (told, here) if len(some) > 2), food)


def favourites(places, home):
  """The LATEST places in town where they went for something to eat or to drink, gave it
  five stars and had something to say about it: their numbers, the last one first."""
  best = [
    n
    for n, place in enumerate(places)
    if place['kind'] in OUT
    and place['stars'] == 5
    and says(place)
    and km(place['spot'], home) <= TOWN
  ]
  return sorted(best, key=lambda n: places[n]['days'][-1], reverse=True)[:LATEST]


def _feasts(year):
  """[(a day when everybody knows what to eat, what the board says that week, the kind of
  place that it asks for, or None)]"""
  easter = summit_cities.orthodox_easter(year)
  return [
    (date(year, 1, 1), 'Καλή χρονιά, με γεμάτο στομάχι.', None),
    (easter - timedelta(59), 'Έχει Τσικνοπέμπτη. Κάρβουνα, λοιπόν.', 'grill'),
    (easter - timedelta(48), 'Καθαρά Δευτέρα. Λαγάνα και θαλασσινά.', 'fish'),
    (date(year, 3, 25), '25η Μαρτίου. Μπακαλιάρος σκορδαλιά, όπως κάθε χρόνο.', 'fish'),
    (easter, 'Μεγάλη Εβδομάδα. Το κρέας περιμένει την Κυριακή.', 'fish'),
    (date(year, 8, 15), 'Δεκαπενταύγουστος. Άδειασε η πόλη, θα βρούμε τραπέζι.', None),
    (date(year, 10, 28), '28η Οκτωβρίου. Μετά την παρέλαση, τραπέζι.', None),
    (date(year, 12, 25), 'Μετά τους κουραμπιέδες, κανονικό φαγητό.', None),
  ]


def _line(start, week):
  """What the board says in the week that starts then, and the kind that it asks for."""
  for day, line, kind in _feasts(start.year) + _feasts(start.year + 1):
    if 0 <= (day - start).days < 7:
      return line, kind
  return SAYS[week % len(SAYS)], None


def _in_season(text, day):
  """What they wrote, without what it says about the summer when it isn't one."""
  if 5 <= day.month <= 9:
    return text
  sentences = re.split(r'(?<=[.!;])\s+', text)
  return ' '.join(one for one in sentences if not any(word in one for word in SUMMER))


def _queues(places, home):
  """Their favourites in two queues, each in an order by chance: the tavernas, and all the
  others. They are never as long, or the same two would meet again too soon."""
  queues = [], []
  for n in favourites(places, home):
    queues[places[n]['kind'] != 'table'].append(n)
  while math.gcd(*map(len, queues)) > 1:
    max(queues, key=len).pop()  # where they haven't been for the longest
  by_chance = lambda n: hashlib.sha256(b'%d %s' % (LUCK, places[n]['id'].encode())).digest()
  return [sorted(queue, key=by_chance) for queue in queues]


def board(places, home, today):
  """The board of this week: {start, end, picks, says}. The picks are two places, each with
  what they wrote about it: [(number, text)]. says is a line under them. None when they
  don't have enough favourites in town.

  Every Monday the first of each queue goes on the board, and then to the end of its queue.
  So the two are of different kinds, and none of them was there last week. When everybody
  eats the same that week, one of them is the first that has it."""
  queues, this_week = _queues(places, home), None
  if min(map(len, queues)) > 1:
    for week in range((today - MONDAY).days // 7 + 1):
      start = MONDAY + timedelta(weeks=week)
      line, kind = _line(start, week)
      two = [min(queue, key=lambda n: places[n]['kind'] != kind) for queue in queues]
      for queue, n in zip(queues, two):
        queue.remove(n)
        queue.append(n)
      picks = [(n, _in_season(places[n]['text'], start)) for n in two]
      this_week = {'start': start, 'end': start + timedelta(6), 'picks': picks, 'says': line}
  return this_week


def most_read(places):
  """The numbers of the READ places with words that most people have looked at. None of them,
  when a file doesn't say how many did."""
  read = [n for n, place in enumerate(places) if place['text'] and place.get('views')]
  return sorted(read, key=lambda n: -places[n]['views'])[:READ]


def never(places):
  """The numbers of the places on the napkin: those that they didn't like and wrote why. The
  one with the most to say comes first, and the last word is the shortest."""
  bad = [n for n, place in enumerate(places) if 0 < place['stars'] <= BAD and place['text']]
  return sorted(bad, key=lambda n: -len(places[n]['text']))


def menu(places):
  """[(kind, first, more, rest)] of the places with stars, all of them by their numbers,
  but for those on the napkin. first are to be read with what they wrote: those that they
  are sure of, then by their stars, the ones that say something before the others, by how
  many people have looked at them. more are the others that say something, and rest the ones
  with nothing but stars, [(stars, numbers)]."""
  rows, bad = collections.defaultdict(list), never(places)
  for n, place in enumerate(places):
    if place['stars'] and n not in bad:
      rows[place['kind']].append(n)

  def best(n):
    place = places[n]
    return not place['sure'], -place['stars'], not says(place), -place.get('views', 0)

  found = []
  for kind in KINDS:
    numbers = sorted(rows[kind], key=best)
    first, more = numbers[:SHOWN], [n for n in numbers[SHOWN:] if says(places[n])]
    names = [n for n in numbers[SHOWN:] if n not in more]
    # One or two more aren't worth a tap, nor a list of names.
    if len(more) <= 2:
      first, more = first + more, []
    if not more and len(names) <= 2:
      first, names = first + names, []
    rest = collections.defaultdict(list)
    for n in names:
      rest[places[n]['stars']].append(n)
    if first:
      found.append((kind, first, more, sorted(rest.items(), reverse=True)))
  return found


def fives(places):
  """(how many places have five stars from them, how many have any), when they are many and
  one at least didn't deserve them. Otherwise None."""
  stars = [place['stars'] for place in places if place['stars']]
  return (stars.count(5), len(stars)) if len(stars) >= MANY and min(stars) <= BAD else None


def notes(places, home):
  """{the number of a place: what is special about it}: 'first' for the oldest, 'often'
  where they go the most, 'far' for the one the farthest from home and 'alone' where nobody
  else has written anything."""
  numbers = range(len(places))
  found = {min(numbers, key=lambda n: places[n]['days'][0]): 'first'}
  often = max(numbers, key=lambda n: len(places[n]['days']))
  if len(places[often]['days']) >= OFTEN:
    found[often] = 'often'
  found[max(numbers, key=lambda n: km(places[n]['spot'], home))] = 'far'
  found.update((n, 'alone') for n in numbers if places[n]['alone'])
  return found


###############################################################################
# The maps on the paper
###############################################################################
def _mercator(lat):
  return math.degrees(math.log(math.tan(math.pi / 4 + math.radians(lat) / 2)))


def on_map(spot, edges):
  """Where a spot is on a map, in % from its left and its top, or None if it isn't."""
  lat, lon = spot
  west, south, east, north = edges
  if not (west <= lon <= east and south <= lat <= north):
    return None
  top, bottom = _mercator(north), _mercator(south)
  return 100 * (lon - west) / (east - west), 100 * (top - _mercator(lat)) / (top - bottom)


def ratio(edges):
  """The width of a map to its height."""
  west, south, east, north = edges
  return (east - west) / (_mercator(north) - _mercator(south))


def stains(places, maps):
  """([the stains of each map], the places on none of them). A stain is {x, y, size,
  places}: where it is and how wide, in %, and the numbers of all that are too close to one
  another to have their own, the best one first. What is on a map is one stain on the next
  one that is wide enough for all of it, with that map as its `map`, and is in the stain of
  that one from there on."""
  sheets, before, left = [], [], list(range(len(places)))
  best = lambda n: (places[n]['kind'] in FOOD, *map(places[n].get, ('sure', 'stars', 'days')))
  for number, sheet in enumerate(maps):
    tall, found = ratio(sheet['edges']), []
    for n in left:
      at = on_map(places[n]['spot'], sheet['edges'])
      if at:
        found.append({'x': at[0], 'y': at[1], 'places': [n]})
    left = [n for n in left if not any(n in stain['places'] for stain in found)]
    joined = []
    for stain in found:
      for other in joined:
        # The height of a map isn't as many % of it as its width.
        apart = math.hypot(stain['x'] - other['x'], (stain['y'] - other['y']) / tall)
        if apart < CLOSE:
          count = len(other['places'])
          for side in ('x', 'y'):
            other[side] = (other[side] * count + stain[side]) / (count + 1)
          other['places'] += stain['places']
          break
      else:
        joined.append(stain)
    for closer, everybody in reversed(before):
      west, south, east, north = maps[closer]['edges']
      at = on_map(((south + north) / 2, (west + east) / 2), sheet['edges'])
      there = [stain for stain in joined if 'map' in stain]
      if at and everybody and not any(everybody[0] in stain['places'] for stain in there):
        joined.append({'x': at[0], 'y': at[1], 'places': everybody, 'map': closer})
    for stain in joined:
      stain['places'] = sorted(stain['places'], key=best, reverse=True)
      stain['size'] = min(3 + len(stain['places']) ** 0.5, 10)
    before.append((number, [n for stain in joined for n in stain['places']]))
    # The big ones are under the small ones.
    sheets.append(sorted(joined, key=lambda stain: -stain['size']))
  return sheets, left


def town_of(stain, places, edges):
  """The town on a wide map that has most of the places of a stain, for its name. None for a
  place on its own, which has one already, and on a map of the streets."""
  west, _south, east, _north = edges
  if len(stain['places']) < 2 or east - west < WIDE:
    return None
  towns = collections.Counter(places[n]['where'] for n in stain['places'] if places[n]['where'])
  return towns.most_common(1)[0][0] if towns else None


def _middle(stain, wide, tall):
  """The middle of a stain, in px, on a map that is so wide."""
  return stain['x'] * wide / 100, stain['y'] * wide / tall / 100


def _box(stain, side, wide, tall):
  """Left, top, right and bottom of its name on that side of it, in px."""
  (x, y), half = _middle(stain, wide, tall), max(SMALLEST, stain['size'] * wide / 100) / 2
  long = LETTER * len(stain['name']) + 12
  left = {'right': x + half, 'left': x - half - long}.get(side, x - long / 2)
  top = {'above': y - half - LINE, 'below': y + half}.get(side, y - LINE / 2)
  return left, top, left + long, top + LINE


def _has_room(stain, side, stains, wide, tall):
  """Whether its name fits there: on the map, and away from the others and their names."""
  left, top, right, bottom = _box(stain, side, wide, tall)
  if left < 0 or right > wide or top < 0 or bottom > wide / tall:
    return False
  for other in stains:
    if other is stain:
      continue
    x, y = _middle(other, wide, tall)
    if left - 5 < x < right + 5 and top - 3 < y < bottom + 3:
      return False
    if other['room']:
      a, b, c, d = _box(other, other['side'], wide, tall)
      if left < c and a < right and top < d and b < bottom:
        return False
  return True


def with_names(stains, names, tall):
  """The stains of a map with their `name`, the `side` that it is on and its `room`: 2 when
  it is there on a phone too, 1 only on a desk and 0 when others are in the way, so that it
  comes up only for whoever points at its stain. tall is the ratio() of the map."""
  named = [stain | {'name': name, 'room': 0} for stain, name in zip(stains, names)]
  for wide in SHEETS:
    for stain in named:
      if stain['room']:
        continue
      # Away from the closest edge first.
      sides = ('right', 'left') if stain['x'] < 60 else ('left', 'right')
      free = (s for s in (*sides, 'above', 'below') if _has_room(stain, s, named, wide, tall))
      side = next(free, None)
      stain['side'] = side or sides[0]
      stain['room'] = 0 if not side else 2 if wide == SHEETS[0] else 1
  return named


###############################################################################
# The receipts and the bill
###############################################################################
def receipts(places, top, since, today, match_days):
  """One for every year since the first thing they sent: [{year, tables, photo, tennis}].
  tables are [(the day, the number of the place)], the first one first, photo the number of
  the last one of top from that year, since those that are there only for this come after
  the most seen, and tennis how many matches they played."""
  tables = collections.defaultdict(list)
  for n, place in enumerate(places):
    for day in map(date.fromisoformat, place['days']):
      tables[day.year].append((day, n))
  tennis = collections.Counter(day.year for day in match_days)
  photos = {int(one['day'][:4]): n for n, one in enumerate(top)}
  return [
    {
      'year': year,
      'tables': sorted(tables[year]),
      'photo': photos.get(year),
      'tennis': tennis[year],
    }
    for year in range(date.fromisoformat(since).year, today.year + 1)
  ]


def level(points, since, at):
  """{level, of, to, ready}: the level of so many points, how many levels there are, how
  many points it takes to the next one and the day it comes, if they go on as they did
  since their first day. to and ready are None at the top, and ready also when that
  takes a lifetime."""
  number = sum(points >= start for start in LEVELS)
  found = {'level': number, 'of': len(LEVELS), 'to': None, 'ready': None}
  if number < len(LEVELS):
    first, last = date.fromisoformat(since), date.fromisoformat(at)
    found['to'] = LEVELS[number] - points
    days = math.ceil(found['to'] * max(1, (last - first).days) / max(1, points))
    found['ready'] = last + timedelta(days) if days < A_LIFETIME else None
  return found
