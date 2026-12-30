"""What a DJ puts on their page (dj.py), and a set from its link (dj_sets.py)."""

from datetime import date
from datetime import datetime
from datetime import timedelta
import io
import os
import sys
from types import SimpleNamespace
import unittest
from unittest import mock

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'main'))

from PIL import Image
import requests

import dj
import dj_sets
import gigs
import photo

TODAY = date(2027, 3, 10)
NOW = datetime(2027, 3, 10, 22, 30)


def a_set(name, **more):
  url = 'https://www.mixcloud.com/somebody/%s/' % name
  return {'id': name, 'site': 'mixcloud', 'url': url, 'what': 'x', 'title': name} | more


def with_sets(*names):
  data = dj.EMPTY
  for name in names:
    data = dj.with_set(data, a_set(name))
  return data


def titles(rows):
  return [one.get('title') or one['where'] for one in dj.there(rows)]


class DjTest(unittest.TestCase):
  def test_a_night_is_over_in_the_morning(self):
    for hour, day in ((0, 9), (5, 9), (7, 9), (8, 10), (23, 10)):
      self.assertEqual(dj.tonight(datetime(2027, 3, 10, hour, 59)), date(2027, 3, day), hour)

  def test_the_booth(self):
    booth = lambda **values: [dj.named(dj.EMPTY, values)[key] for key in ('name', 'flag')]
    self.assertEqual(booth(name='  Somebody \n loud ', flag='gr'), ['Somebody loud', 'gr'])
    self.assertEqual(booth(name='x' * 99, flag='poures'), ['x' * dj.NAME, 'poures'])
    # A flag that nobody has leaves the one that is there.
    self.assertEqual(booth(flag='<b>'), ['', dj.FLAG])
    self.assertEqual(booth(), ['', dj.FLAG])
    self.assertIn(dj.FLAG, dj.FLAGS)
    self.assertEqual(dj.EMPTY['name'], '')  # and what everybody starts with stays as it is

  def test_the_last_set_is_on_top(self):
    data = with_sets('warm-up', 'peak', 'closing')
    self.assertEqual(titles(data['sets']), ['closing', 'peak', 'warm-up'])
    # Twice the same one is the one that was there, on top again.
    again = dj.with_set(data, a_set('warm-up', id='other', title='Warm up'))
    self.assertEqual(titles(again['sets']), ['Warm up', 'closing', 'peak'])
    self.assertEqual(titles(dj.called(data, 'peak', '  At   four ')['sets'])[1], 'At four')
    self.assertEqual(dj.called(data, 'peak', '   '), data)
    self.assertEqual(dj.called(data, 'nope', 'x'), data)

  def test_the_crate_is_only_so_big(self):
    data = with_sets(*map(str, range(dj.SETS)))
    with self.assertRaises(gigs.Wrong):
      dj.with_set(data, a_set('more'))
    self.assertEqual(len(dj.with_set(data, a_set('7'))['sets']), dj.SETS)
    data = dj.taken_down(data, 'sets', '7', NOW)
    self.assertEqual(titles(dj.with_set(data, a_set('more'))['sets'])[0], 'more')

  def test_a_night(self):
    typed = {'where': ' The   roof ', 'day': '2027-03-10', 'url': 'tickets.example.com/1'}
    one = dj.night(typed, TODAY)
    self.assertEqual((one['where'], one['day']), ('The roof', '2027-03-10'))
    self.assertEqual(one['url'], 'https://tickets.example.com/1')
    self.assertEqual(dj.night(typed | {'url': ''}, TODAY)['url'], '')
    self.assertNotEqual(dj.night(typed, TODAY)['id'], one['id'])
    for wrong in (
      {'where': '  '},
      {'day': ''},
      {'day': None},
      {'day': '2027-02-30'},
      {'day': '2027-03-09'},
      {'url': 'javascript:alert(1)//.'},
    ):
      with self.subTest(wrong), self.assertRaises(gigs.Wrong):
        dj.night(typed | wrong, TODAY)

  def test_the_next_night_is_first(self):
    data = dj.EMPTY
    for where, day in (('May', '2027-05-01'), ('Tonight', '2027-03-10'), ('April', '2027-04-01')):
      data = dj.with_night(data, dj.night({'where': where, 'day': day}, TODAY))
    coming = lambda today: [(one['where'], one['left']) for one in dj.coming(data['nights'], today)]
    self.assertEqual(coming(TODAY), [('Tonight', 0), ('April', 22), ('May', 52)])
    # It is over by itself, and doesn't take up any room then.
    self.assertEqual(coming(TODAY + timedelta(1)), [('April', 21), ('May', 51)])
    swept = dj.swept(data, TODAY + timedelta(1), NOW)
    self.assertEqual(titles(swept['nights']), ['May', 'April'])
    full = data | {'nights': data['nights'] * dj.NIGHTS}
    with self.assertRaises(gigs.Wrong):
      dj.with_night(full, data['nights'][0])

  def test_an_hour_to_put_it_back(self):
    data = dj.with_photo(with_sets('one', 'two'), {'id': 'p'})
    data = dj.with_night(
      data, dj.night({'where': 'Roof', 'day': '2027-03-10'}, TODAY) | {'id': 'n'}
    )
    for what, id in (('sets', 'one'), ('nights', 'n'), ('photos', 'p')):
      with self.subTest(what):
        down = dj.taken_down(data, what, id, NOW)
        self.assertEqual(len(dj.there(down[what])), len(data[what]) - 1)
        self.assertEqual(dj.put_back(down, what, id), data)
        self.assertEqual(dj.swept(down, TODAY, NOW + timedelta(minutes=59)), down)
        gone = dj.swept(down, TODAY, NOW + timedelta(minutes=61))
        self.assertEqual(len(gone[what]), len(data[what]) - 1)
        self.assertEqual(dj.put_back(gone, what, id), gone)

  def test_what_is_on_the_paper(self):
    typed = '  Nothing   to see \r\n\n City: Lisbon: the port \nDoors 23:00\nName:\n Shoes : \n'
    data = dj.with_bio(dj.EMPTY, typed)
    self.assertEqual(
      [dj.taped(line) for line in data['bio']],
      [
        ('Nothing to see', None),
        ('City', 'Lisbon: the port'),
        ('Doors 23:00', None),  # a clock is no reason for tape
        ('Name', ''),
        ('Shoes ', ''),
      ],
    )
    self.assertEqual(dj.with_bio(data, '\n'.join(data['bio'])), data)
    self.assertEqual(dj.with_bio(data, None)['bio'], [])
    full = dj.with_bio(data, '\n'.join(['x' * 999] * 99))['bio']
    self.assertEqual((len(full), len(full[0])), (dj.BIO, dj.LINE))

  def test_a_photo_is_only_dots(self):
    """As many as there are lamps, without its colours or anything else that it says."""
    exif = Image.Exif()
    exif[0x010E] = 'Some bar'
    raw = io.BytesIO()
    Image.linear_gradient('L').resize((900, 600)).convert('RGB').save(raw, 'JPEG', exif=exif)
    data, size = photo.dots(raw.getvalue(), dj.DOTS)
    image = Image.open(io.BytesIO(data))
    self.assertEqual((image.format, image.mode, image.size), ('PNG', 'L', size))
    self.assertEqual(size, (160, 107))
    self.assertEqual((image.getexif(), image.info), ({}, {}))
    self.assertEqual(image.getextrema(), (0, 255))
    self.assertLessEqual(len(set(image.getdata())), 32)


class DjSetsTest(unittest.TestCase):
  def test_a_link(self):
    mixcloud, soundcloud, youtube = (
      ('mixcloud', 'https://www.mixcloud.com/somebody/late-set/', '/somebody/late-set/'),
      ('soundcloud', 'https://soundcloud.com/somebody/late-set'),
      ('youtube', 'https://www.youtube.com/watch?v=abc_EFG-123', 'abc_EFG-123'),
    )
    for text, found in (
      ('https://www.mixcloud.com/somebody/late-set/', mixcloud),
      ('mixcloud.com/somebody/late-set', mixcloud),
      ('https://m.mixcloud.com/somebody/late-set/listeners/?utm_source=x', mixcloud),
      # What a phone gives to share has words in front.
      (
        'Check out "Late set" by Somebody\nhttps://soundcloud.com/somebody/late-set?si=1',
        soundcloud,
      ),
      ('https://m.soundcloud.com/somebody/late-set#t=1:20', soundcloud),
      ('https://www.youtube.com/watch?v=abc_EFG-123&t=99s', youtube),
      ('https://youtu.be/abc_EFG-123?si=xyz', youtube),
      ('https://music.youtube.com/watch?v=abc_EFG-123', youtube),
      ('https://m.youtube.com/live/abc_EFG-123?feature=share', youtube),
      ('youtube.com/shorts/abc_EFG-123', youtube),
    ):
      with self.subTest(text):
        self.assertEqual(dj_sets.find(text)[: len(found)], found)
    self.assertEqual(
      dj_sets.find('https://www.mixcloud.com/somebody/playlists/summer/')[2],
      '/somebody/playlists/summer/',
    )
    # The part that makes a set private open for whoever has the link.
    secret = 'https://soundcloud.com/somebody/late-set/s-AbCd'
    self.assertEqual(dj_sets.find(secret + '?in=x')[1], secret)
    greek = 'https://www.mixcloud.com/somebody/καλοκαίρι/'
    self.assertEqual(dj_sets.find(greek)[2], '/somebody/%s/' % requests.utils.quote('καλοκαίρι'))

  def test_not_a_link_of_a_set(self):
    for text in (
      None,
      '',
      'a set',
      'https://example.com/somebody/late-set',
      'https://mixcloud.com.example.com/somebody/late-set',
      'https://example.com/?u=https://soundcloud.com/somebody/late-set',
      'https://www.mixcloud.com/somebody/',
      'https://soundcloud.com/somebody',
      'https://www.youtube.com/@somebody',
      'https://www.youtube.com/watch?v=short',
      'https://www.youtube.com/watch?v=abc_EFG-123"><script>',
      'https://[mixcloud.com/somebody/late-set',
      'javascript:alert(1)',
    ):
      with self.subTest(text), self.assertRaises(gigs.Wrong):
        dj_sets.find(text)

  def told(self, text, status=200, said=None, down=False):
    """The set from a link, when the site answers this."""

    def get(address, params, timeout):
      self.assertIn(address, [site.ask for site in dj_sets.SITES.values()])
      self.asked = params['url']
      if down:
        raise requests.ConnectionError
      json = mock.Mock(side_effect=ValueError) if said is None else lambda: said
      return SimpleNamespace(status_code=status, ok=status < 400, json=json)

    with mock.patch.object(dj_sets.requests, 'get', get):
      return dj_sets.from_link(text)

  def test_what_it_is_called(self):
    mixcloud, soundcloud = 'mixcloud.com/x/late-set_2/', 'soundcloud.com/x/late-set'
    one = self.told(mixcloud, said={'title': ' Late   <set> '})
    self.assertEqual((one['site'], one['title']), ('mixcloud', 'Late <set>'))
    self.assertEqual(self.asked, one['url'])
    self.assertEqual(len(self.told(mixcloud, said={'title': 'x' * 200})['title']), dj_sets.TITLE)
    said = {'title': 'Late set by Somebody', 'author_name': 'Somebody'}
    self.assertEqual(self.told(soundcloud, said=said)['title'], 'Late set')
    # Without an answer it is what the address says.
    for silence in ({'down': True}, {'status': 500}, {'said': []}, {'said': {'title': None}}, {}):
      with self.subTest(silence):
        self.assertEqual(self.told(mixcloud, **silence)['title'], 'Late set 2')
        self.assertEqual(self.told(soundcloud, **silence)['title'], 'Late set')
        self.assertEqual(self.told('youtu.be/abc_EFG-123', **silence)['title'], 'YouTube')

  def test_one_that_nobody_else_can_hear(self):
    for text, status in (
      ('mixcloud.com/x/y/', 404),
      ('soundcloud.com/x/y', 404),
      ('youtu.be/abc_EFG-123', 404),
      ('youtu.be/abc_EFG-123', 401),
      ('youtu.be/abc_EFG-123', 403),
    ):
      with self.subTest(text, status=status), self.assertRaises(gigs.Wrong):
        self.told(text, status=status)
    # This may be about us, and not about the set.
    self.assertEqual(self.told('soundcloud.com/x/y', status=403)['title'], 'Y')

  def test_the_number_of_soundcloud(self):
    """Its player takes the address of a set too, but not the short one of its app."""
    track = 'https%3A%2F%2Fapi.soundcloud.com%2Ftracks%2F123'
    for player in (track, track + '%3Fsecret_token%3Ds-AbCd'):
      html = (
        '<iframe src="https://w.soundcloud.com/player/?visual=true&amp;url=%s&show=1">' % player
      )
      one = self.told('on.soundcloud.com/AbCd', said={'title': 'Late', 'html': html})
      self.assertEqual(one['what'], requests.utils.unquote(player))
      self.assertIn('url=%s' % player, dj_sets.player(one))
    with self.assertRaises(gigs.Wrong):
      self.told('https://on.soundcloud.com/AbCd', down=True)
    one = self.told('soundcloud.com/x/late-set', down=True)
    self.assertEqual(one['what'], 'https://soundcloud.com/x/late-set')

  def test_what_plays_it(self):
    for text, player in (
      ('mixcloud.com/x/y/', 'https://player-widget.mixcloud.com/widget/iframe/?'),
      ('soundcloud.com/x/y', 'https://w.soundcloud.com/player/?'),
      ('youtu.be/abc_EFG-123', 'https://www.youtube-nocookie.com/embed/abc_EFG-123?'),
    ):
      with self.subTest(text):
        found = dj_sets.player(self.told(text, down=True))
        self.assertTrue(found.startswith(player), found)
        self.assertRegex(found, 'auto_?play=(1|true)')  # they have tapped already
    found = dj_sets.player(self.told('mixcloud.com/x/y/', down=True))
    self.assertIn('feed=%2Fx%2Fy%2F', found)
    self.assertIn('mini=1', found)  # as low as the bar that goes around the site with it


if __name__ == '__main__':
  unittest.main()
