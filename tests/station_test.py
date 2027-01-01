"""What is on Poures Radio at any moment (main/static/src/script/site/station-clock.ts), and whether
everything that it plays and says is there (main/station.py). The clock needs node and `pnpm
install`, as the site does."""

import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import unittest

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..')
sys.path.insert(0, os.path.join(ROOT, 'main'))

import i18n  # noqa: E402
import mp3  # noqa: E402
import station  # noqa: E402

HOUR = 60 * 60 * 1000  # ms
EVENING = 1798736400000
FADE = 9  # seconds at the end of a song (bin/radio_songs.mjs)
APART = 3  # other songs, before the same one comes again
GREEK = re.compile('[α-ωά-ώ]')


def file_of(name):
  return {'key': name, 's': station.files()[name]['s']}


ON = {
  'songs': [file_of(name) for name in station.SONGS],
  'news': dict(file_of(station.NEWS), pips=station.PIPS),
  'rests': [file_of(name) for name in station.RESTS],
}


@unittest.skipUnless(shutil.which('node'), 'needs node')
class ClockTest(unittest.TestCase):
  def play(self, *asked):
    """All that tests/station_clock.js has to say, for each of (the station, from when, how many
    turns)."""
    asked = [{'station': on, 'at': at, 'turns': turns} for on, at, turns in asked]
    done = subprocess.run(
      ['node', os.path.join(ROOT, 'tests', 'station_clock.js'), json.dumps(asked)],
      capture_output=True,
      cwd=ROOT,
      text=True,
      timeout=60,
    )
    self.assertEqual(done.returncode, 0, done.stderr)
    return json.loads(done.stdout)

  def test_a_week_of_it(self):
    [week] = self.play((ON, EVENING + 1000, 8200))['played']
    self.assertTrue(week['isSame'])  # what comes is what came
    on = week['on']
    self.assertGreater(on[-1]['ends'] - on[0]['starts'], 7 * 24 * HOUR)
    long = {one['key']: one['s'] for one in [*ON['songs'], *ON['rests'], ON['news']]}
    for one, after in zip(on, on[1:]):
      self.assertEqual(after['starts'], one['ends'])  # it never stops
      self.assertGreater(after['count'], one['count'])
      # Between two songs there is always somebody.
      self.assertEqual(one['kind'] == 'song', after['kind'] != 'song')
      if one['kind'] != 'song':
        self.assertEqual((after['song'], after['key']), (one['song'], one['song']))
    for one in on[1:-1]:
      lasts, whole = (one['ends'] - one['starts']) / 1000, long[one['key']]
      if one['kind'] == 'song':
        # It stops a little before its end, and by then it fades.
        self.assertTrue(0 <= whole - lasts < FADE, one)
      else:
        self.assertAlmostEqual(lasts, whole, places=2)
    # The last of the pips is the hour, every hour.
    news = [one['starts'] + station.PIPS * 1000 for one in on if one['kind'] == 'news']
    self.assertEqual({at % HOUR for at in news}, {0})
    self.assertEqual({after - at for at, after in zip(news, news[1:])}, {HOUR})
    # Nobody hears the same song again soon, also around the news, and all of them are on.
    songs = [one['song'] for one in on if one['kind'] == 'song']
    for n, song in enumerate(songs):
      self.assertNotIn(song, songs[n + 1 : n + 1 + APART])
    times = [songs.count(name) for name in station.SONGS]
    self.assertLess(max(times), 1.2 * min(times))

  def test_whoever_turns_it_on_later_hears_the_same(self):
    [all_of_it] = self.play((ON, EVENING, 60))['played']
    middle = all_of_it['on'][31]
    late = (middle['starts'] + middle['ends']) // 2
    [later] = self.play((ON, late, 9))['played']
    self.assertEqual(later['on'], all_of_it['on'][31:40])

  def test_a_handful_of_songs(self):
    some = [dict(ON, songs=ON['songs'][:count]) for count in range(1, 6)]
    for count, one in enumerate(self.play(*[(on, EVENING, 90) for on in some])['played'], 1):
      with self.subTest(count):
        self.assertEqual({turn['song'] for turn in one['on']}, {*list(station.SONGS)[:count]})
        for turn, after in zip(one['on'], one['on'][1:]):
          self.assertEqual(after['starts'], turn['ends'])

  def test_the_bands_of_the_studio_come_in_between(self):
    first = EVENING // HOUR
    hours = range(first, first + 48)

    def with_guests(many, seconds):
      guests = [
        {'key': '%d-%d' % (hour, place), 's': seconds(hour + place), 'hour': hour, 'place': place}
        for hour in hours
        for place in range(many)
      ]
      return dict(ON, guests=guests)

    whole = {one['key']: one['s'] for one in ON['songs']}
    cases = ((1, lambda n: 200, 1), (6, lambda n: 130 + n * 37 % 140, 6), (3, lambda n: 600, 2))
    asked = [(with_guests(*case[:2]), EVENING, 2300) for case in cases]
    for (many, _, least), (on, *_), one in zip(cases, asked, self.play(*asked)['played']):
      with self.subTest(many):
        self.assertTrue(one['isSame'])
        long = {guest['key']: guest for guest in on['guests']}
        heard = []
        for turn, after in zip(one['on'], one['on'][1:]):
          self.assertEqual(after['starts'], turn['ends'])
          self.assertEqual(turn['kind'] == 'song', after['kind'] != 'song')
          if turn['kind'] == 'news':
            self.assertEqual((turn['starts'] + station.PIPS * 1000) % HOUR, 0)
          if turn['kind'] != 'song':
            continue
          lasts = (turn['ends'] - turn['starts']) / 1000
          if turn['key'] in long:
            # From its first second to its last, and in its own hour.
            self.assertAlmostEqual(lasts, long[turn['key']]['s'], places=2)
            self.assertEqual(turn['starts'] // HOUR, long[turn['key']]['hour'])
            heard.append(turn['key'])
          else:
            self.assertTrue(0 <= whole[turn['key']] - lasts < FADE, turn)
        self.assertEqual(len(set(heard)), len(heard))
        # Only very long ones don't all fit in, or the others would stop too early.
        for hour in hours[:-1]:
          self.assertGreaterEqual(sum(key.startswith('%d-' % hour) for key in heard), least, hour)

  def test_it_knows_everything_that_is_played(self):
    told = self.play()
    self.assertEqual({*told['takes']}, {*station.SONGS})
    self.assertEqual({*told['beds']}, {station.NEWS, *station.RESTS})
    for name, seconds in told['beds'].items():
      self.assertEqual(station.files()[name]['s'], seconds)


class StationTest(unittest.TestCase):
  def test_every_file_is_there(self):
    files = station.files()
    self.assertEqual({*files}, {*station.SONGS, station.NEWS, *station.RESTS})
    folder = os.path.join(ROOT, 'main', 'static', 'radio')
    self.assertEqual({*os.listdir(folder)}, {name + '.mp3' for name in files})
    for name, told in files.items():
      with self.subTest(name):
        with open(os.path.join(folder, name + '.mp3'), 'rb') as file:
          data = file.read()
        # Another file without another mark would be in nobody's browser for a year.
        self.assertEqual(hashlib.sha256(data).hexdigest()[:8], told['mark'])
        self.assertEqual(station.address(name), '/p/radio/%s.mp3?%s' % (name, told['mark']))
        seconds = sum(frame.seconds for frame in mp3.frames(data))
        self.assertAlmostEqual(seconds, told['s'], delta=0.2)
        if name in station.SONGS:
          self.assertRegex(told['loud'], r'^\d{96}$')
          self.assertTrue(60 <= told['pace'] <= 180)

  def test_it_says_everything_in_every_language(self):
    told = [line for song in station.SONGS.values() for line in song]
    for line in (*told, station.HELLO, station.NO_NEWS, *station.TALK):
      if not GREEK.search(line):
        continue  # techno is techno
      for lang in i18n.LANGUAGES[1:]:
        with self.subTest(line, lang=lang):
          said = i18n.WORDS[lang][line]
          self.assertNotRegex(said, GREEK)
          # Nobody can hear a dash, or what is in brackets.
          self.assertNotRegex(said, '[–—()/]')

  def test_everything_is_older_than_a_century(self):
    years = {name: station.year_of(song) for name, song in station.SONGS.items()}
    self.assertEqual((years['seikilos'], years['bach'], years['mozart']), ('∞', '17??', '1783'))
    for name, year in years.items():
      if year.isdigit():
        self.assertLess(int(year), 1900, name)
    # One of the things that they say is about the newest one of them.
    newest = max(year for year in years.values() if year.isdigit())
    self.assertTrue(any(newest in line for line in station.TALK))

  def test_a_greek_name_in_another_language(self):
    line = 'Tennis. Χορτιάτης won, with Petros, 2–1.'
    self.assertEqual(station.read_out(line, 'en'), 'Tennis. Chortiatis won, with Petros, 2–1.')
    self.assertEqual(station.read_out(line, 'el'), line)


if __name__ == '__main__':
  unittest.main()
