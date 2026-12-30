"""The summits (main/summits.py): what is said of when, and the map."""

import collections
import io
import os
import sys
import unittest
from datetime import date, datetime

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'main'))

from PIL import Image  # noqa: E402
import photo  # noqa: E402
import summits  # noqa: E402
from summit_samples import SAMPLES  # noqa: E402


def say(text, **values):
  return text.format(**values)


def sample(ref):
  return next(s for s in SAMPLES if s.id == ref)


class SummitsTest(unittest.TestCase):
  def test_when(self):
    for ref, everyone, members in [
      ('davos', '2010–11', 'Χειμώνας 2010–11'),
      ('malta', '2011', 'Καλοκαίρι 2011'),
      ('stockholm', 'Από το 2013', 'Από το 2013'),
      ('camp-2014', '2014', 'Ιούλιος 2014'),
      ('tokyo', '2015–2018', '2015–2018'),
    ]:
      self.assertEqual(summits.years(sample(ref), say), everyone)
      self.assertEqual(summits.when(sample(ref), say), members)
    self.assertEqual(summits.years(sample('davos')._replace(year=1999), say), '1999–00')

  def test_every_country_has_its_flag(self):
    style = os.path.join(os.path.dirname(summits.__file__), 'static', 'src', 'style')
    css = ''
    for name in ('flags.css', 'summits.css'):
      with open(os.path.join(style, name), encoding='utf-8') as file:
        css += file.read()
    for code, _ in summits.COUNTRIES:
      self.assertIn('.fi-%s {' % code, css)

  def test_the_days_it_was_held(self):
    rows = summits.days(['2022-05-01 The hills', '2021-10-17 it Rome'])
    self.assertEqual([row['name'] for row in rows], ['Rome', 'The hills'])
    self.assertEqual([row['country'] for row in rows], ['it', ''])
    self.assertEqual(rows[0]['day'], date(2021, 10, 17))
    for wrong in ('2021-10-17', '2021-10-17 it', '17/10/2021 Rome', '2021-02-30 Rome'):
      with self.assertRaisesRegex(ValueError, wrong):
        summits.days([wrong])

  def test_order(self):
    self.assertEqual(sorted(reversed(SAMPLES), key=summits.sort_key), SAMPLES)
    # In the same year the month or the season decides.
    year = [sample('malta')._replace(year=2019, period=p) for p in ('2', '', 'winter')]
    self.assertEqual(sorted(reversed(year), key=summits.sort_key), year)

  def test_one_is_ahead_until_its_last_day_is_over(self):
    first, last = date(2030, 5, 2), date(2030, 5, 5)
    one = sample('porto')._replace(year=2030, period='5', starts=first, ends=last)
    for today, ahead, begun in [
      (date(2030, 5, 1), True, False),
      (first, True, True),
      (last, True, True),
      (date(2030, 5, 6), False, True),
    ]:
      self.assertEqual(summits.is_ahead(one, today), ahead, today)
      self.assertEqual(summits.has_begun(one, today), begun, today)
    # The old ones, of which nobody wrote the days, never are.
    self.assertFalse(summits.is_ahead(sample('porto'), date(2000, 1, 1)))
    self.assertTrue(summits.has_begun(sample('porto'), date(2000, 1, 1)))
    # Two in the same month go by their first day.
    later = one._replace(name='Athens', starts=last)
    self.assertEqual(sorted([later, one], key=summits.sort_key), [one, later])

  def test_chart(self):
    chart = summits.chart(SAMPLES, [s.name for s in SAMPLES])
    self.assertEqual([s.id for s in chart['far']], ['tokyo'])
    pins = {pin['summit'].id: pin for pin in chart['pins']}
    self.assertEqual(len(pins), 7)
    for pin in pins.values():
      self.assertTrue(0 < pin['x'] < 100 and 0 < pin['y'] < 100, pin)
    self.assertLess(pins['madrid']['x'], pins['vienna']['x'])
    self.assertLess(pins['stockholm']['y'], pins['malta']['y'])
    self.assertTrue(summits.NARROWEST - 0.01 <= chart['ratio'] <= summits.WIDEST + 0.01)
    # The drawing covers the frame on every side.
    self.assertLessEqual(chart['left'], 0)
    self.assertLessEqual(chart['top'], 0)
    self.assertGreaterEqual(chart['left'] + chart['width'], 99.9)

  def test_chart_at_the_edges(self):
    self.assertIsNone(summits.chart([], []))
    nowhere = sample('malta')._replace(lat=None, lon=None)
    self.assertIsNone(summits.chart([nowhere], ['x']))
    for lat, lon in [(34, 44), (70, -24), (38.72, -9.14)]:
      one = sample('malta')._replace(lat=lat, lon=lon)
      chart = summits.chart([one], ['Λισαβόνα'])
      self.assertTrue(0 <= chart['pins'][0]['x'] <= 100 and 0 <= chart['pins'][0]['y'] <= 100)
      self.assertLessEqual(chart['left'], 0)
      self.assertGreaterEqual(chart['left'] + chart['width'], 99.9)


Photo = collections.namedtuple('Photo', 'name taken taken_hour created')


class StoryTest(unittest.TestCase):
  def tell(self, summit, *photos, today=date(2024, 6, 1)):
    photos = [Photo(name, at, hour, i) for i, (name, at, hour) in enumerate(photos)]
    return [
      (part['number'], part['day'], ''.join(photo.name for photo, _ in part['photos']))
      for part in summits.story(summit, photos, today)
    ]

  def test_the_days_of_a_trip_in_order(self):
    told = self.tell(
      sample('camp-2014'),
      ('d', datetime(2014, 7, 14, 9, 0), True),
      ('x', None, False),
      ('c', datetime(2014, 7, 12), False),  # only its day: after the others of it
      ('b', datetime(2014, 7, 12, 22, 5), True),
      ('a', datetime(2014, 7, 12, 8, 30), True),
      ('y', datetime(2000, 1, 1, 0, 0), True),  # a camera that lost its date
      ('z', datetime(2023, 5, 5, 10, 0), True),  # a scan
    )
    self.assertEqual(
      told,
      [(1, date(2014, 7, 12), 'abc'), (3, date(2014, 7, 14), 'd'), (None, None, 'xyz')],
    )

  def test_each_photo_goes_to_the_time_it_was_held(self):
    held = summits.days(['2014-05-07 pt Porto', '2014-05-14 it Rome', '2016-10-02 fr Paris'])
    photos = [
      Photo(name, taken, True, datetime(2024, 1, 1, 0, i))
      for i, (name, taken) in enumerate(
        [
          ('a', datetime(2014, 5, 14, 9, 0)),
          ('b', datetime(2014, 5, 10, 23, 0)),  # the week between: the nearest
          ('c', datetime(2014, 5, 11, 1, 0)),
          ('d', datetime(2015, 8, 1, 12, 0)),  # none was near
          ('e', None),
          ('f', datetime(2014, 5, 5, 12, 0)),
        ]
      )
    ]
    goes_on = sample('camp-2014')._replace(ongoing=True)
    told = summits.story(goes_on, photos, date(2024, 1, 2), held)
    self.assertEqual(
      [
        (c['held'] and c['held']['name'], ''.join(photo.name for photo, _ in c['photos']))
        for c in told
      ],
      [('Porto', 'fb'), ('Rome', 'ca'), (None, 'de')],
    )
    self.assertEqual(summits.story(goes_on, [], date(2024, 1, 2), held), [])

  def test_only_the_photos_say_if_it_is_day_by_day(self):
    # The same for one that goes on over the years and for one that was once.
    for ref, year in (('stockholm', 2016), ('tokyo', 2016), ('camp-2014', 2014)):
      first, tenth = ('a', datetime(year, 7, 3, 9, 0), True), datetime(year, 7, 12, 23, 0)
      self.assertEqual(
        self.tell(sample(ref), ('b', tenth, True), first),
        [(1, date(year, 7, 3), 'a'), (10, date(year, 7, 12), 'b')],
      )
      # A day more and it is a stream, still in order.
      self.assertEqual(
        self.tell(
          sample(ref),
          ('x', None, False),
          ('c', datetime(year, 7, 13, 1, 0), True),
          ('b', tenth, True),
          first,
        ),
        [(None, None, 'abcx')],
      )

  def test_years_apart_are_a_stream(self):
    photos = [
      Photo('b', datetime(2022, 1, 2, 9, 0), True, 0),
      Photo('a', datetime(2013, 7, 12, 9, 0), True, 1),
      Photo('x', datetime(2024, 9, 1, 9, 0), True, 2),  # not yet, so not true
    ]
    (part,) = summits.story(sample('stockholm'), photos, date(2024, 6, 1))
    self.assertEqual(
      [(photo.name, taken and taken.year) for photo, taken in part['photos']],
      [('a', 2013), ('b', 2022), ('x', None)],
    )

  def test_one_day_alone_is_not_day_1(self):
    at = datetime(2014, 7, 12, 9, 0)
    self.assertEqual(self.tell(sample('camp-2014'), ('a', at, True)), [(None, at.date(), 'a')])

  def test_the_faces_of_the_credits_are_in_even_rows(self):
    for most, rows in ((5, [0, 1, 5, 3, 4, 4, 5, 5, 4]), (3, [0, 1, 3, 3, 3, 3, 3, 3, 3])):
      counts = [0, 1, 5, 6, 7, 8, 9, 10, 11]
      self.assertEqual([summits.in_a_row(count, most) for count in counts], rows)
    self.assertEqual(summits.in_a_row(4, 3), 2)

  def test_no_dates_or_no_photos(self):
    self.assertEqual(self.tell(sample('malta')), [])
    self.assertEqual(self.tell(sample('malta'), ('a', None, False)), [(None, None, 'a')])

  def test_a_winter_ends_in_the_next_year(self):
    self.assertTrue(summits.belongs(sample('davos'), date(2011, 2, 20), date(2024, 1, 1)))
    self.assertFalse(summits.belongs(sample('malta'), date(2012, 2, 20), date(2024, 1, 1)))

  def jpeg(self, taken=None):
    exif = Image.Exif()
    if taken:
      exif.get_ifd(photo.EXIF_IFD)[photo.DATE_TAKEN] = taken
    out = io.BytesIO()
    Image.effect_noise((900, 900), 90).save(out, 'JPEG', exif=exif, quality=95)
    return out.getvalue()

  def test_when_a_photo_was_taken(self):
    raw, at = self.jpeg('2014:07:12 21:40:05'), datetime(2014, 7, 12, 21, 40, 5)
    self.assertEqual(photo.taken(raw), (at, True))
    # The camera knows better than the name, and the start of the file is enough.
    self.assertEqual(photo.taken(raw[:4000], 'IMG-20200101-WA0001.jpg'), (at, True))
    for broken in ('0000:00:00 00:00:00', '    :  :     :  :  ', None):
      self.assertEqual(photo.taken(self.jpeg(broken), 'image.jpg'), (None, False))
    self.assertEqual(photo.taken(b'Exif\0\0nonsense', ''), (None, False))

  def test_when_from_the_name(self):
    for name, at, hour in [
      ('PXL_20240713_184502123.jpg', datetime(2024, 7, 13, 18, 45, 2), True),
      ('20240713_184502.jpg', datetime(2024, 7, 13, 18, 45, 2), True),
      ('IMG-20240713-WA0004.jpg', datetime(2024, 7, 13), False),
      ('Screenshot_2024-07-13-18-45-02.png', datetime(2024, 7, 13), False),
      ('1000012345.jpg', None, False),
      ('IMG_4021.HEIC', None, False),
      ('20241399_1.jpg', None, False),
      ('120240713999.jpg', None, False),
    ]:
      self.assertEqual(photo.taken(b'', name), (at, hour), name)


if __name__ == '__main__':
  unittest.main()
