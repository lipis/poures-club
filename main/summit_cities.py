"""Cities the founders can put to the vote for the next summit
(control/summit_vote.py). Which of them are on the ballot is saved in the
datastore, never here.

Plain module: no App Engine imports. Greek source text with English in
i18n.EN; the names of the cities are in English, like those of the summits.
"""

import collections
import datetime
import math

from unidecode import unidecode

import countries

City = collections.namedtuple('City', 'key name country lat lon blurb')

CITIES = [
  City('belgrade', 'Belgrade', 'rs', 44.787, 20.457, 'Μπαρ που επιπλέουν στον Δούναβη'),
  City('bologna', 'Bologna', 'it', 44.494, 11.343, 'Ζυμαρικά, στοές και φοιτητόκοσμος'),
  City('bucharest', 'Bucharest', 'ro', 44.427, 26.103, 'Παλιά πόλη που δεν κοιμάται'),
  City('budapest', 'Budapest', 'hu', 47.498, 19.040, 'Ιαματικά λουτρά και μπαρ σε παλιές αυλές'),
  City('gdansk', 'Gdańsk', 'pl', 54.352, 18.647, 'Λιμάνι στη Βαλτική και μπίρες'),
  City('innsbruck', 'Innsbruck', 'at', 47.269, 11.404, 'Οι Άλπεις πάνω από την παλιά πόλη'),
  City('istanbul', 'Istanbul', 'tr', 41.009, 28.978, 'Δύο ήπειροι και ατελείωτο φαγητό'),
  City('krakow', 'Kraków', 'pl', 50.061, 19.937, 'Τεράστια πλατεία και μπαρ στα υπόγεια'),
  City('ljubljana', 'Ljubljana', 'si', 46.056, 14.506, 'Μικρή και πράσινη, με τις Άλπεις δίπλα'),
  City('lugano', 'Lugano', 'ch', 46.004, 8.951, 'Λίμνη, βουνά και ιταλικό φαγητό'),
  City('malaga', 'Málaga', 'es', 36.721, -4.421, 'Χωμάτινα γήπεδα, παραλία και σαρδέλες'),
  City('milan', 'Milan', 'it', 45.464, 9.19, 'Απεριτίβο στα κανάλια και San Siro'),
  City('munich', 'Munich', 'de', 48.137, 11.575, 'Μπιραρίες και οι Άλπεις μια ώρα δρόμος'),
  City('plovdiv', 'Plovdiv', 'bg', 42.150, 24.750, 'Ρωμαϊκό θέατρο και στενά με μπαρ'),
  City('salzburg', 'Salzburg', 'at', 47.8, 13.045, 'Κάστρο, βουνά και μπίρα από μοναστήρι'),
  City('sarajevo', 'Sarajevo', 'ba', 43.856, 18.413, 'Τσεβάπι και βουνά γύρω γύρω'),
  City('skopje', 'Skopje', 'mk', 41.998, 21.435, 'Παλιό παζάρι και ένα φαράγγι δίπλα'),
  City('sofia', 'Sofia', 'bg', 42.698, 23.322, 'Το βουνό πάνω από την πόλη'),
  City('trieste', 'Trieste', 'it', 45.65, 13.777, 'Καφές, θάλασσα και τρεις χώρες δίπλα δίπλα'),
  City('venice', 'Venice', 'it', 45.438, 12.327, 'Κανάλια, στενά και κρασί στο πόδι'),
  City('vienna', 'Vienna', 'at', 48.208, 16.374, 'Καφέ, σνίτσελ και μουσική'),
  City('warsaw', 'Warsaw', 'pl', 52.23, 21.012, 'Μεγάλη πόλη, καλό φαγητό και νυχτερινή ζωή'),
  City('wroclaw', 'Wrocław', 'pl', 51.108, 17.038, 'Νησάκια, γέφυρες και νάνοι στους δρόμους'),
  City('zagreb', 'Zagreb', 'hr', 45.815, 15.982, 'Καφές στην πλατεία, παλιά πόλη στον λόφο'),
]

# The casino of each city, or the one near it, and whether it runs poker
# tournaments (checked in December 2026).
Casino = collections.namedtuple('Casino', 'name url poker')
CASINOS = {
  'belgrade': Casino('Grand Casino Admiral', 'https://grandcasinoadmiral.rs/', True),
  'bucharest': Casino("Gentlemen's Poker Club", 'https://gpc.ro/en/', True),
  'budapest': Casino('Las Vegas Casino Corvin', 'https://lasvegascasino.hu/en/', False),
  'innsbruck': Casino(
    'Casino Innsbruck', 'https://www.casinos.at/en/casinos/innsbruck/games/poker', True
  ),
  'ljubljana': Casino('Grand Casino Mons', 'https://casinoji.si/mons/', False),
  'lugano': Casino("Casinò Campione d'Italia", 'https://casinocampioneditalia.it/', True),
  'milan': Casino("Casinò Campione d'Italia", 'https://casinocampioneditalia.it/', True),
  'munich': Casino(
    'Spielbank Bad Wiessee',
    'https://www.spielbanken-bayern.de/spielbanken/bad-wiessee/pokerturniere-in-bad-wiessee',
    True,
  ),
  'salzburg': Casino(
    'Casino Salzburg', 'https://www.casinos.at/en/casinos/salzburg/games/poker', True
  ),
  'sarajevo': Casino('Coloseum Club', 'https://coloseum-club.com/', False),
  'sofia': Casino('Palms Royale', 'https://palmsroyalesofia.com/en/poker', True),
  'trieste': Casino('Grand Casino Lipica', 'https://casinoji.si/en/lipica/', False),
  'venice': Casino("Ca' Noghera", 'https://www.casinovenezia.it/en/sede/ca-noghera', False),
  'vienna': Casino('Casino Wien', 'https://www.casinos.at/en/casinos/wien', False),
  'zagreb': Casino('Grand Casino Admiral', 'https://www.grandcasinoadmiral.hr/', True),
}
BY_KEY = {city.key: city for city in CITIES}

# The airport a trip starts from in each country of countries.py.
Home = collections.namedtuple('Home', 'airport city lat lon')
HOMES = {
  'gr': Home('SKG', 'Thessaloniki', 40.520, 22.971),
  'cy': Home('LCA', 'Larnaca', 34.875, 33.625),
  'dk': Home('CPH', 'Copenhagen', 55.618, 12.656),
  'de': Home('FRA', 'Frankfurt', 50.033, 8.571),
  'ch': Home('GVA', 'Geneva', 46.238, 6.109),
  'es': Home('MAD', 'Madrid', 40.472, -3.561),
  'sg': Home('SIN', 'Singapore', 1.359, 103.989),
}
# The airport (or all of a city's: MIL) to fly to for each city.
AIRPORTS = {
  'belgrade': 'BEG',
  'bologna': 'BLQ',
  'bucharest': 'BUH',
  'budapest': 'BUD',
  'gdansk': 'GDN',
  'innsbruck': 'INN',
  'istanbul': 'IST',
  'krakow': 'KRK',
  'ljubljana': 'LJU',
  'lugano': 'MIL',
  'malaga': 'AGP',
  'milan': 'MIL',
  'munich': 'MUC',
  'plovdiv': 'SOF',
  'salzburg': 'SZG',
  'sarajevo': 'SJJ',
  'skopje': 'SKP',
  'sofia': 'SOF',
  'trieste': 'TRS',
  'venice': 'VCE',
  'vienna': 'VIE',
  'warsaw': 'WAW',
  'wroclaw': 'WRO',
  'zagreb': 'ZAG',
}
SAME_PLACE = 40  # km: a summit this close to a city was in it


def named(name):
  """The city of this name, with or without its accents, or None."""
  plain = unidecode(name).casefold().strip()
  return next((city for city in CITIES if unidecode(city.name).casefold() == plain), None)


def known(keys):
  """The cities of these keys, once each, in the order given."""
  return [BY_KEY[key] for key in dict.fromkeys(keys) if key in BY_KEY]


def distance(a, b):
  """Kilometres between two (lat, lon) in a straight line."""
  lat1, lon1, lat2, lon2 = map(math.radians, a + b)
  half = (
    math.sin((lat2 - lat1) / 2) ** 2
    + math.cos(lat1) * math.cos(lat2) * math.sin((lon2 - lon1) / 2) ** 2
  )
  return 2 * 6371 * math.asin(math.sqrt(half))


def trips(city, homes):
  """[(country, kilometres to the nearest ten)] from each of these countries,
  in the order of countries.py."""
  return [
    (home, int(round(distance(HOMES[home][2:], (city.lat, city.lon)), -1)))
    for home in countries.COUNTRIES
    if home in homes
  ]


def long_weekend(day):
  """The Thursday and the Sunday of the week: when the summits are."""
  monday = day - datetime.timedelta(days=day.weekday())
  return monday + datetime.timedelta(days=3), monday + datetime.timedelta(days=6)


def orthodox_easter(year):
  """Meeus, for the Julian calendar, 13 days behind until 2099."""
  moon = (19 * (year % 19) + 15) % 30
  month, day = divmod(moon + (2 * (year % 4) + 4 * (year % 7) - moon + 34) % 7 + 114, 31)
  return datetime.date(year, month, day + 1) + datetime.timedelta(days=13)


def catholic_easter(year):
  """The Gauss and Meeus way, for any year."""
  a, (b, c) = year % 19, divmod(year, 100)
  moon = (19 * a + b - b // 4 - (b - (b + 8) // 25 + 1) // 3 + 15) % 30
  week = (32 + 2 * (b % 4) + 2 * (c // 4) - moon - c % 4) % 7
  late = (a + 11 * moon + 22 * week) // 451
  month, day = divmod(moon + week - 7 * late + 114, 31)
  return datetime.date(year, month, day + 1)


def weekends_in(month, today):
  """The Thursdays of the long weekends of a month, '2030-02', that are still ahead."""
  first = datetime.date.fromisoformat(month + '-01')
  thursday = first + datetime.timedelta(days=(3 - first.weekday()) % 7)
  days = [thursday + datetime.timedelta(weeks=week) for week in range(5)]
  return [day for day in days if day.month == first.month and day > today]


def weekends(day):
  """The Thursdays of the next April and May's long weekends, without the two
  Easters."""
  year = day.year if day < datetime.date(day.year, 4, 1) else day.year + 1
  easters = (orthodox_easter(year), catholic_easter(year))
  first = datetime.date(year, 4, 1)
  thursday = first + datetime.timedelta(days=(3 - first.weekday()) % 7)
  days = [thursday + datetime.timedelta(weeks=week) for week in range(9)]
  ends = [(day, long_weekend(day)[1]) for day in days]
  return [day for day, sunday in ends if sunday.month < 6 and sunday not in easters]


def flights(home, city, day):
  """Kayak, filled in: there on the Thursday, or on `day` when that is sooner,
  and back on the Sunday."""
  thursday, sunday = long_weekend(day)
  return 'https://www.kayak.com/flights/%s-%s/%s/%s?sort=bestflight_a' % (
    HOMES[home].airport,
    AIRPORTS[city.key],
    min(day, thursday),
    sunday,
  )


def middle_first(cities, homes):
  """The most in the middle first: where the longest trip is the shortest."""
  return sorted(
    cities, key=lambda city: (max((km for _, km in trips(city, homes)), default=0), city.name)
  )


def been(city, summits):
  """The years there was already a summit in the city."""
  return sorted(
    {
      summit.year
      for summit in summits
      if summit.lat is not None
      and summit.lon is not None
      and distance((city.lat, city.lon), (summit.lat, summit.lon)) < SAME_PLACE
    }
  )


def leaders(counts, vetoes=(), wanted=()):
  """The keys with the most votes; none before the first vote. Whatever has a veto is
  never ahead, and a tie goes to what the guest star wants."""
  counts = {key: count for key, count in counts.items() if count and key not in vetoes}
  most = max(counts.values(), default=0)
  first = [key for key, count in counts.items() if count == most]
  return [key for key in first if key in wanted] or first
