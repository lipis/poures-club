"""Made-up summits for the tests. The real ones are only on the site."""

import collections

Sample = collections.namedtuple(
  'Sample',
  'id name country lat lon year period place year_end ongoing founding starts ends days groups'
  ' cover weekends could',
)


def _sample(id, name, country, lat, lon, year, period='', **more):
  rest = {'place': '', 'year_end': None, 'ongoing': False, 'founding': False}
  rest = {**rest, 'starts': None, 'ends': None, 'days': (), 'groups': (), 'cover': None, **more}
  rest = {'weekends': (), 'could': (), **rest}
  return Sample(id, name, country, lat, lon, year, period, **rest)


# Oldest first.
SAMPLES = [
  _sample('davos', 'Davos', 'ch', 46.803, 9.837, 2010, 'winter', founding=True),
  _sample('malta', 'Malta', 'mt', 35.899, 14.514, 2011, 'summer'),
  _sample('porto', 'Porto', 'pt', 41.158, -8.629, 2012),
  _sample('stockholm', 'Stockholm', 'se', 59.329, 18.069, 2013, ongoing=True),
  _sample('camp-2014', 'Tennis Camp', 'fr', 43.296, 5.370, 2014, '7', place='By the sea'),
  _sample('tokyo', 'Tokyo', 'jp', 35.677, 139.650, 2015, year_end=2018),
  _sample('madrid', 'Madrid', 'es', 40.417, -3.704, 2019),
  _sample('vienna', 'Vienna', 'at', 48.208, 16.374, 2020),
]
