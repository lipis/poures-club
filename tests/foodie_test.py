"""The menu, the board of the week, the maps, the receipts and the file of the hidden page of
the foodie."""

from datetime import date
from datetime import timedelta
import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'main'))

import foodie
import i18n

HOME = [40.0, 23.0]
IN_LANGS = dict.fromkeys(foodie.LANGS, 'something')
MAPS = [
  {'picture': 'map-1', 'edges': [22.9, 39.9, 23.1, 40.1], 'name': IN_LANGS},
  {'picture': 'map-2', 'edges': [20, 35, 28, 42], 'name': IN_LANGS, 'by': None},
]
COOK = {
  'picture': 'cook',
  'hand': [15, 50],
  'dish': [0, 90, 40, 85, 10],
  'title': IN_LANGS,
  'more': IN_LANGS,
  'enough': IN_LANGS,
}


def place(name='Made up', **more):
  """A place at home with five stars, but for what it is told."""
  return {
    'name': name,
    'where': 'Town',
    'kind': 'table',
    'what': 'taverna',
    'spot': HOME,
    'id': 'x',
    'stars': 5,
    'days': ['2024-05-01'],
    'text': '',
    'sure': False,
    'alone': False,
    'picture': '',
  } | more


def file(**more):
  return {
    'at': '2026-01-10',
    'since': '2024-05-01',
    'link': 'https://example.com/profile',
    'home': HOME,
    'points': 1600,
    'seen': 900,
    'people': 1000,
    'counts': {'reviews': 2, 'photos': 30},
    'whats': {'taverna': IN_LANGS},
    'places': [
      place(views=70),
      place('Another', stars=0, days=['2025-02-02', '2025-01-01', '2025-01-01']),
    ],
    'top': [{'picture': 'top-1', 'place': 1, 'day': '2025-01-01', 'video': True}],
    'plates': [{'picture': 'plate-1', 'place': 0, 'wide': [1, 2, 3, 4], 'tall': [5, 6, 7, -8]}],
    'maps': MAPS,
    'words': dict.fromkeys(foodie.LANGS, dict.fromkeys(foodie.WORDS, ' some words ')),
  } | more


class FoodieTest(unittest.TestCase):
  def test_file(self):
    found = foodie.clean(file(more='of it'))
    self.assertEqual(sorted(found), sorted(file()))
    self.assertEqual(found['places'][1]['days'], ['2025-01-01', '2025-02-02'])  # once each
    self.assertEqual([row['views'] for row in found['places']], [70, 0])
    self.assertEqual(found['words']['da']['story'], 'some words')
    self.assertEqual(found['counts'], {'reviews': 2, 'photos': 30})
    self.assertEqual(
      foodie.pictures(found),
      {'plate-1': 'webp', 'top-1': 'jpg', 'map-1': 'svg', 'map-2': 'svg', 'share': 'jpg'},
    )
    whose = {'name': 'Somebody', 'link': 'https://example.com/'}
    self.assertEqual(foodie.clean(file(maps=[MAPS[0] | {'by': whose}]))['maps'][0]['by'], whose)
    cooking = foodie.clean(file(cook=COOK))
    self.assertEqual(cooking['cook'], COOK)
    self.assertEqual(foodie.pictures(cooking)['cook'], 'jpg')
    towns = {'Town': IN_LANGS}
    self.assertEqual(foodie.clean(file(towns=towns))['towns'], towns)
    words = file()['words']
    for wrong in (
      None,
      [],
      {},
      file(at='10 January'),
      file(at='2024-01-01'),  # before the first thing they sent
      file(link='javascript:alert()'),
      file(home=[91, 0]),
      file(points='many'),
      file(places=[]),
      file(places=[place(stars=6), place()]),
      file(places=[place(days=[]), place()]),
      file(places=[place(kind='shoes'), place()]),
      file(places=[place(what='shoes'), place()]),
      file(top=[]),
      file(top=[{'picture': 'top-1', 'place': 2, 'day': '2025-01-01'}]),
      file(plates=[{'picture': 'plate-1', 'place': 0, 'wide': [1, 2, 3]}]),
      file(maps=[MAPS[0] | {'edges': [23.1, 39.9, 22.9, 40.1]}]),
      file(maps=[MAPS[0] | {'by': {'name': 'Somebody', 'link': 'ftp://example.com/'}}]),
      file(towns={'Town': {'el': 'x'}}),
      file(cook={'picture': 'cook'}),
      file(cook=COOK | {'hand': [15, 88]}),  # lower than an end of the dish
      file(cook=COOK | {'dish': [40, 90, 0, 85, 10]}),
      file(cook=COOK | {'dish': [0, 90, 40, 85]}),
      file(cook=COOK | {'dish': [0, 90, 40, 185, 10]}),
      file(cook=COOK | {'more': {'el': 'x'}}),
      file(words={'el': words['el']}),
      file(words=words | {'es': {'ask': 'x'}}),
    ):
      with self.assertRaises(ValueError):
        foodie.clean(wrong)

  def test_link(self):
    link = foodie.link_to(place('Bread & Butter', id='ChIJ_x'))
    self.assertTrue(link.startswith('https://www.google.com/maps/search/?'))
    self.assertIn('query=Bread+%26+Butter&query_place_id=ChIJ_x', link)

  def test_tonight(self):
    self.assertAlmostEqual(foodie.km(HOME, [41.0, 23.0]), 111.2, delta=0.1)
    far = [38.0, 23.7]
    places = [
      place(),
      place(spot=far),
      place(stars=4),
      place(kind='sleep'),
      place(kind='fish'),
      place(kind='grill'),
    ]
    self.assertEqual(foodie.near(places, HOME), [0, 4, 5])
    self.assertEqual(foodie.near(places[:4], HOME), [0, 1])  # too few of them close to home
    # The ones with something to say, when they are enough.
    told = [place(text='Good'), place(picture='place-1'), place(text='Bad', stars=1)]
    self.assertEqual(foodie.near([*places, *told], HOME), [0, 4, 5, 6, 7])
    self.assertEqual(foodie.near([*places, *told, place(text='Good')], HOME), [6, 7, 9])

  def favourites(self):
    """Four tavernas and then five others in town, that they like, with a word about each."""
    kinds = ['table'] * 4 + ['fish', 'grill', 'sweet', 'fish', 'grill']
    return [
      place(kind=kind, id='id-%d' % n, days=['2024-05-%02d' % (20 - n)], text='Good. No, great!')
      for n, kind in enumerate(kinds)
    ]

  def test_board(self):
    places = self.favourites()
    others = [
      place(text='Good', stars=4),
      place(text='Good', kind='walk'),
      place(text='Good', spot=[40.2, 23.0]),
      place(),  # with nothing to say about it
    ]
    self.assertEqual(foodie.favourites([*others, *places], HOME), list(range(4, 13)))
    seen, before = [], []
    for week in range(150):
      monday = foodie.MONDAY + timedelta(weeks=week)
      board = foodie.board([*places, *others], HOME, monday)
      # The same all week.
      sunday = monday + timedelta(6)
      self.assertEqual((board['start'], board['end']), (monday, sunday))
      self.assertEqual(foodie.board([*places, *others], HOME, sunday), board)
      two = [number for number, text in board['picks']]
      self.assertEqual([number < 4 for number in two], [True, False])
      self.assertFalse({*two} & {*before}, monday)
      seen, before = [*seen, tuple(two)], two
    # Until the first feast that asks for something, everybody has a turn before anybody
    # comes back, and the same two don't meet again.
    self.assertEqual(sorted(table for table, other in seen[4:8]), [0, 1, 2, 3])
    self.assertEqual(sorted(other for table, other in seen[4:9]), [4, 5, 6, 7, 8])
    self.assertEqual(len({*seen[:9]}), 9)

  def test_board_with_too_few(self):
    places = self.favourites()
    self.assertIsNone(foodie.board(places[3:], HOME, foodie.MONDAY))
    self.assertIsNone(foodie.board(places[:5], HOME, foodie.MONDAY))
    self.assertIsNone(foodie.board([], HOME, foodie.MONDAY))
    self.assertIsNone(foodie.board(places, HOME, foodie.MONDAY - timedelta(1)))
    self.assertTrue(foodie.board(places[2:7], HOME, foodie.MONDAY))

  def test_board_says(self):
    places = self.favourites()
    says = lambda *day: foodie.board(places, HOME, date(*day))['says']
    self.assertEqual(says(2027, 1, 4), foodie.SAYS[1])
    self.assertEqual(says(2027, 1, 11), foodie.SAYS[2])
    # On a feast, and all of its week. The new year starts in the last week of the old one.
    for day, words, kind in (
      ((2026, 12, 28), 'Καλή χρονιά', None),
      ((2029, 1, 1), 'Καλή χρονιά', None),
      ((2027, 3, 4), 'Τσικνοπέμπτη', 'grill'),
      ((2027, 3, 15), 'Καθαρά Δευτέρα', 'fish'),
      ((2027, 3, 25), '25η Μαρτίου', 'fish'),
      ((2027, 4, 26), 'Μεγάλη Εβδομάδα', 'fish'),
      ((2028, 4, 16), 'Μεγάλη Εβδομάδα', 'fish'),
      ((2027, 8, 15), 'Δεκαπενταύγουστος', None),
      ((2027, 10, 28), '28η Οκτωβρίου', None),
      ((2027, 12, 25), 'κουραμπιέδες', None),
    ):
      with self.subTest(day):
        self.assertIn(words, says(*day))
        number, text = foodie.board(places, HOME, date(*day))['picks'][1]
        self.assertIn(kind, (None, places[number]['kind']))
    for line in (*foodie.SAYS, *(line for day, line, kind in foodie._feasts(2027))):
      self.assertIn(line, i18n.EN)

  def test_board_in_season(self):
    """What they wrote about the summer is on the board only then."""
    text = 'Good food. Το καλοκαίρι έχει και αυλή! We loved it.'
    places = [one | {'text': text} for one in self.favourites()]
    texts = lambda *day: [text for number, text in foodie.board(places, HOME, date(*day))['picks']]
    self.assertEqual(texts(2027, 1, 20), ['Good food. We loved it.'] * 2)
    self.assertEqual(texts(2027, 7, 20), [text] * 2)

  def test_most_read(self):
    places = [place(views=9), *(place(text='Good', views=n) for n in (3, 0, 5, 1, 2, 4, 6))]
    self.assertEqual(foodie.most_read(places), [7, 3, 6, 1, 5])
    self.assertEqual(foodie.most_read([place(text='Good')]), [])  # from an older file

  def test_menu(self):
    places = [
      place(stars=3),
      place(kind='fish', stars=4),
      place(stars=0),
      place(),
      place(text='Good'),
      place(stars=4, sure=True, text='Without a second thought'),
    ]
    self.assertEqual(foodie.menu(places), [('fish', [1], [], []), ('table', [5, 4, 3, 0], [], [])])

  def test_long_menu(self):
    """The first ones of a kind, the others with something to say, and the names of the rest."""
    last = foodie.SHOWN
    first = [place(text='Good', views=90 - n) for n in range(last)]
    more = [place(text='Good', views=views) for views in (1, 3)] + [place(picture='place-1')]
    rest = [place(stars=stars) for stars in (2, 5, 4)]
    self.assertEqual(
      foodie.menu([*rest, *more, *first]),
      [('table', [*range(6, 6 + last)], [4, 3, 5], [(5, [1]), (4, [2]), (2, [0])])],
    )
    # One or two of them have room next to the first ones, with words or without.
    ((_kind, shown, others, names),) = foodie.menu([*first, *more[1:], *rest])
    self.assertEqual((shown, others, len(names)), ([*range(last + 2)], [], 3))
    ((_kind, shown, others, names),) = foodie.menu([*first, *more[1:], *rest[1:]])
    self.assertEqual((len(shown), others, names), (last + 4, [], []))

  def test_never(self):
    places = [
      place(stars=1, text='Never again'),
      place(stars=2),  # they don't say why
      place(stars=3, text='Neither good nor bad'),
      place(stars=0, text='No stars for it'),
      place(stars=2, text='We waited for two hours'),
    ]
    self.assertEqual(foodie.never(places), [4, 0])
    # What is on the napkin isn't on the menu.
    self.assertEqual(foodie.menu(places), [('table', [2, 1], [], [])])

  def test_fives(self):
    many, bad = [place() for _ in range(foodie.MANY)], place(stars=2)
    found = foodie.fives([*many, bad, place(stars=0)])
    self.assertEqual(found, (foodie.MANY, foodie.MANY + 1))
    self.assertIsNone(foodie.fives([*many[2:], bad]))
    self.assertIsNone(foodie.fives([*many, place(stars=3)]))  # nothing that they didn't like

  def test_notes(self):
    often = ['2024-06-%02d' % day for day in range(1, 1 + foodie.OFTEN)]
    places = [
      place(days=often),
      place(days=['2020-01-01']),
      place(spot=[48.8, 2.3]),
      place(alone=True),
    ]
    self.assertEqual(foodie.notes(places, HOME), {0: 'often', 1: 'first', 2: 'far', 3: 'alone'})
    self.assertNotIn(0, foodie.notes([place(days=often[1:]), *places[1:]], HOME))

  def test_stains(self):
    self.assertIsNone(foodie.on_map([48.8, 2.3], MAPS[0]['edges']))
    x, y = foodie.on_map(HOME, MAPS[0]['edges'])
    self.assertAlmostEqual(x, 50)
    self.assertAlmostEqual(y, 50, delta=0.1)
    # A degree of latitude is taller than one of longitude is wide.
    self.assertAlmostEqual(foodie.ratio(MAPS[0]['edges']), 0.766, delta=0.001)
    places = [
      place(stars=4),
      place(spot=[40.001, 23.001]),
      place(spot=[40.05, 23.05]),
      place(spot=[38.0, 23.7]),
      place(spot=[48.8, 2.3]),
      place(spot=[40.002, 23.0], kind='walk'),
    ]
    (city, land), beyond = foodie.stains(places, MAPS)
    self.assertEqual(beyond, [4])
    self.assertEqual([stain['places'] for stain in city], [[1, 0, 5], [2]])  # the best one first
    self.assertGreater(city[0]['size'], city[1]['size'])
    # All of the city is one stain on the map of the land.
    self.assertEqual([(s['places'], s.get('map')) for s in land], [([1, 2, 0, 5], 0), ([3], None)])
    self.assertEqual(foodie.stains([], MAPS), ([[], []], []))
    # And all of the land on a wider one: the city is in there, not next to it as well.
    wider = [*MAPS, {'picture': 'map-3', 'edges': [-10, 30, 40, 60], 'name': IN_LANGS}]
    (*_closer, world), beyond = foodie.stains(places, wider)
    self.assertEqual(beyond, [])
    self.assertEqual(
      [(s['places'], s.get('map')) for s in world], [([3, 1, 2, 0, 5], 1), ([4], None)]
    )

  def test_town_of(self):
    places = [place(where='Volos'), place(where=''), place(where='Volos'), place(where='Pilio')]
    town = lambda numbers, sheet=1: foodie.town_of(
      {'places': numbers}, places, MAPS[sheet]['edges']
    )
    self.assertEqual(town([3, 1, 0, 2]), 'Volos')  # where most of them are
    self.assertEqual(town([3, 1, 0]), 'Pilio')  # or the best one
    self.assertIsNone(town([0]))
    self.assertIsNone(town([1, 1]))
    self.assertIsNone(town([0, 2], sheet=0))

  def test_names_on_a_map(self):
    def names(*spots):
      stains = [{'x': x, 'y': y, 'size': 4, 'places': [0]} for x, y, _ in spots]
      named = foodie.with_names(stains, [name for *_, name in spots], 1)
      return [(stain['room'], stain['side']) for stain in named]

    self.assertEqual(names((50, 50, 'One')), [(2, 'right')])
    self.assertEqual(names((90, 50, 'One')), [(2, 'left')])
    # Not on top of another stain, nor of its name.
    self.assertEqual(names((50, 50, 'One'), (62, 50, 'Two')), [(2, 'left'), (2, 'right')])
    self.assertEqual(names((40, 50, 'One'), (40, 55, 'Two'))[1], (2, 'left'))
    # Too long for a phone, or for any map.
    self.assertEqual(names((50, 50, 'A name of thirty and a few so')), [(2, 'above')])
    self.assertEqual(names((50, 50, 'A name that only a wide map can take')), [(1, 'above')])
    self.assertEqual(names((50, 50, 'A name ' * 20)), [(0, 'right')])
    # They never cover one another.
    crowd = [(20 + 9 * (n % 7), 20 + 6 * (n // 7), 'Place %d' % n) for n in range(49)]
    stains = [{'x': x, 'y': y, 'size': 4, 'places': [0]} for x, y, _ in crowd]
    named = foodie.with_names(stains, [name for *_, name in crowd], 1)
    shown = [foodie._box(s, s['side'], foodie.SHEETS[1], 1) for s in named if s['room']]
    self.assertGreater(len(shown), 5)
    for n, (left, top, right, bottom) in enumerate(shown):
      for a, b, c, d in shown[:n]:
        self.assertFalse(left < c and a < right and top < d and b < bottom)

  def test_receipts(self):
    places = [place(days=['2023-03-01', '2025-01-02']), place(days=['2025-01-01'])]
    top = [{'day': '2025-08-01'}, {'day': '2023-08-01'}, {'day': '2025-01-01'}]
    played = [date(2024, 5, 5), date(2024, 6, 6)]
    found = foodie.receipts(places, top, '2023-01-01', date(2025, 12, 31), played)
    self.assertEqual([row['year'] for row in found], [2023, 2024, 2025])
    # The last one of a year, which the file may have only for its receipt.
    self.assertEqual([row['photo'] for row in found], [1, None, 2])
    self.assertEqual([row['tennis'] for row in found], [0, 2, 0])
    self.assertEqual(found[1]['tables'], [])
    self.assertEqual(found[2]['tables'], [(date(2025, 1, 1), 1), (date(2025, 1, 2), 0)])

  def test_level(self):
    level = foodie.level(1000, '2024-01-01', '2024-01-11')
    self.assertEqual((level['level'], level['of'], level['to']), (5, 10, 500))
    self.assertEqual(level['ready'], date(2024, 1, 16))  # 100 points a day
    self.assertEqual(foodie.level(0, '2024-01-01', '2024-01-01')['level'], 1)
    self.assertEqual(foodie.level(1500, '2024-01-01', '2024-01-11')['level'], 6)
    top = foodie.level(100000, '2024-01-01', '2024-01-11')
    self.assertEqual((top['level'], top['to'], top['ready']), (10, None, None))
    # It would take more than a lifetime.
    self.assertIsNone(foodie.level(1, '2000-01-01', '2026-01-01')['ready'])


if __name__ == '__main__':
  unittest.main()
