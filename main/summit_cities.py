"""Cities near Greece the founders can put to the vote for the next summit
(control/summit_vote.py). Which of them are on the ballot is saved in the
datastore, never here.

Plain module: no App Engine imports. Greek source text with English in
i18n.EN; the names of the cities are in English, like those of the summits.
"""

import collections
import math

City = collections.namedtuple('City', 'key name country lat lon blurb')

CITIES = [
  City('belgrade', 'Belgrade', 'rs', 44.787, 20.457, 'Μπαρ που επιπλέουν στον Δούναβη'),
  City('bucharest', 'Bucharest', 'ro', 44.427, 26.103, 'Παλιά πόλη που δεν κοιμάται'),
  City('budapest', 'Budapest', 'hu', 47.498, 19.040, 'Ιαματικά λουτρά και μπαρ σε παλιές αυλές'),
  City('istanbul', 'Istanbul', 'tr', 41.009, 28.978, 'Δύο ήπειροι και ατελείωτο φαγητό'),
  City('ljubljana', 'Ljubljana', 'si', 46.056, 14.506, 'Μικρή και πράσινη, με τις Άλπεις δίπλα'),
  City('plovdiv', 'Plovdiv', 'bg', 42.150, 24.750, 'Ρωμαϊκό θέατρο και στενά με μπαρ'),
  City('sarajevo', 'Sarajevo', 'ba', 43.856, 18.413, 'Τσεβάπι και βουνά γύρω γύρω'),
  City('skopje', 'Skopje', 'mk', 41.998, 21.435, 'Παλιό παζάρι και ένα φαράγγι δίπλα'),
  City('sofia', 'Sofia', 'bg', 42.698, 23.322, 'Το βουνό πάνω από την πόλη'),
  City('tirana', 'Tirana', 'al', 41.327, 19.819, 'Χρώματα, καφέδες και θάλασσα κοντά'),
  City('vienna', 'Vienna', 'at', 48.208, 16.374, 'Καφέ, σνίτσελ και μουσική'),
  City('zagreb', 'Zagreb', 'hr', 45.815, 15.982, 'Καφές στην πλατεία, παλιά πόλη στον λόφο'),
]
BY_KEY = {city.key: city for city in CITIES}

THESSALONIKI = (40.640, 22.944)


def known(keys):
  """The cities of these keys, once each, in the order given."""
  return [BY_KEY[key] for key in dict.fromkeys(keys) if key in BY_KEY]


def distance(city):
  """Kilometres from Thessaloniki in a straight line, to the nearest ten."""
  lat1, lon1 = map(math.radians, THESSALONIKI)
  lat2, lon2 = math.radians(city.lat), math.radians(city.lon)
  a = (
    math.sin((lat2 - lat1) / 2) ** 2
    + math.cos(lat1) * math.cos(lat2) * math.sin((lon2 - lon1) / 2) ** 2
  )
  return int(round(2 * 6371 * math.asin(math.sqrt(a)), -1))


def leaders(counts):
  """The keys with the most votes; none before the first vote."""
  most = max(counts.values(), default=0)
  return [key for key, count in counts.items() if most and count == most]
