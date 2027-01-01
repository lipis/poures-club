"""The mountains of Snow (main/mountains.py), and their weather (main/mountain_weather.py)."""

import base64
from datetime import date
from datetime import datetime
from datetime import timedelta
import json
import os
import re
import sys
from types import SimpleNamespace
import unittest

MAIN = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'main')
sys.path.insert(0, MAIN)

import i18n  # noqa: E402
import mountain_weather  # noqa: E402
import mountains  # noqa: E402


def mountain_answer(today, days=7):
  """What Open-Meteo says of two places."""

  def place(temp):
    return {
      'current': {
        'temperature_2m': temp,
        'apparent_temperature': temp - 6.2,
        'weather_code': 73,
        'wind_speed_10m': 20.4,
        'wind_gusts_10m': 41.0,
      },
      'daily': {
        'time': [(today + timedelta(n)).isoformat() for n in range(days)],
        'weather_code': [75] + [3] * (days - 1),
        'temperature_2m_max': [temp + 1] * days,
        'temperature_2m_min': [temp - 4] * days,
        'snowfall_sum': [11.9] + [0.0] * (days - 1),
        'wind_gusts_10m_max': [72.3] + [None] * (days - 1),
      },
    }

  return [place(-4.4), place(1.2)]


class MountainsTest(unittest.TestCase):
  def test_every_line_is_in_its_file(self):
    for key, one in mountains.MOUNTAINS.items():
      self.assertEqual(key, one.key)
      with open(os.path.join(MAIN, 'static', 'mountains', key + '.json'), encoding='utf-8') as file:
        drawn = json.load(file)
      ours = [line for row in (*one.runs, *one.lifts) for line in row.lines] + [*one.gone]
      self.assertEqual(sorted(ours), sorted(drawn['lines']))  # each of them once, and no other
      self.assertEqual(len(base64.b64decode(drawn['ground'])), 2 * drawn['columns'] * drawn['rows'])
      for line in drawn['lines'].values():
        for at, most in ((0, drawn['wide']), (1, drawn['high'])):
          self.assertTrue(all(0 <= metres <= most for metres in line[at::2]))

  def test_all_of_it_is_translated(self):
    def texts(value):
      if isinstance(value, str):
        yield value
      elif isinstance(value, (tuple, list)):
        for one in value:
          yield from texts(one)

    said = [*texts(list(mountains.MOUNTAINS.values())), *mountains.COLOURS.values()]
    said += [*mountains.STATES.values(), *(name for _, _, name in mountain_weather.SKY)]
    # Its own name is the same in every language.
    names = {one.name for one in mountains.MOUNTAINS.values()}
    greek = {text for text in said if re.search('[α-ωά-ώ]', text)} - names
    self.assertEqual([text for text in greek if text not in i18n.EN], [])

  def test_the_places_to_sleep(self):
    text = 'A hut | +30 23320 00000 | https://a.example/x | 70 €\n\nB'
    read = mountains.rows_of(text, mountains.stay_of)
    self.assertEqual(
      read,
      [
        mountains.Stay('A hut', '+302332000000', 'https://a.example/x', 70),
        mountains.Stay('B', '', ''),
      ],
    )
    self.assertEqual(mountains.rows_of(mountains.stays_text(read), mountains.stay_of), read)
    for wrong in ('| 70', 'A | javascript:alert(1)', 'A | 70 | 80', 'A | what'):
      with self.assertRaisesRegex(ValueError, re.escape(wrong)):
        mountains.rows_of('B\n' + wrong, mountains.stay_of)
    for one in mountains.MOUNTAINS.values():
      typed = mountains.rows_of(mountains.stays_text(one.stays), mountains.stay_of)
      self.assertEqual(mountains.with_lines(typed, one), list(one.stays))

  def test_what_there_is(self):
    for one in mountains.MOUNTAINS.values():
      read = lambda text, one=one: mountains.rows_of(text, lambda row: mountains.thing_of(row, one))
      self.assertEqual(read(mountains.things_text(one.things)), list(one.things))
      theirs = read('%s | other\n\nSauna' % one.things[0].name)
      self.assertEqual(theirs[0], one.things[0]._replace(line='other'))
      self.assertEqual(theirs[1], mountains.Thing('check-lg', 'Sauna', ''))
      with self.assertRaises(ValueError):
        read('| a line and no name')

  def test_every_price_has_a_name_of_its_own(self):
    for one in mountains.MOUNTAINS.values():
      prices = mountains.prices_of(one)
      self.assertEqual(len(prices), len([*one.passes, *one.rental, *one.lessons]))
      self.assertTrue(
        all(1 <= cost <= mountains.DEAREST for both in prices.values() for cost in both)
      )

  def test_what_the_captain_says(self):
    one, today = mountains.PIGADIA, date(2026, 1, 30)
    ours = mountains.now(one, None, today)
    self.assertEqual(ours[:3], ('', '', None))
    self.assertEqual((ours.is_changed, ours.is_ours), (False, True))
    said = SimpleNamespace(state='open', line='Hi', said_on=today, things='', stays='A hut | 70')
    said.modified = datetime(2026, 1, 30, 7, 15)
    # The last two are of prices that the code had once.
    said.prices = {'Ημερήσια κάρτα': [18, 22], 'Σετ σκι': [20, 25], 'Κάτι παλιό': [9]}
    now = mountains.now(one, said, today)
    self.assertEqual(now[:3], ('open', 'Hi', said.modified))
    self.assertEqual((now.is_changed, now.is_ours), (True, False))
    self.assertEqual(now.prices, ours.prices | {'Ημερήσια κάρτα': [18, 22]})
    self.assertEqual(now.things, one.things)
    later = mountains.now(one, said, today + timedelta(1))
    self.assertEqual(later[:3], ('', '', None))
    self.assertEqual(later.prices, now.prices)


class WeatherTest(unittest.TestCase):
  def test_what_we_keep(self):
    kept = mountain_weather.read(mountain_answer(date(2026, 1, 30)))
    self.assertEqual(kept['top'], ('cloud-snow', 'Χιόνι', -4, -11, 20, 41))
    self.assertEqual(kept['days'][0], ('2026-01-30', 'cloud-snow', 'Χιόνι', -3, -8, 2, 12, 72))
    self.assertEqual(kept['days'][1][-2:], (0, 0))

  def test_every_sky_has_a_name(self):
    for code in (0, 1, 2, 3, 45, 48, 51, 57, 61, 67, 71, 77, 80, 82, 85, 86, 95, 96, 97, 99):
      self.assertEqual(len(mountain_weather.sky(code)), 2)


if __name__ == '__main__':
  unittest.main()
