"""The languages: every text is in all of them, and dates and numbers read right."""

import os
import re
import sys
import unittest
from datetime import date
from unittest import mock

sys.path.insert(
  0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'main')
)

import i18n

BLANK = re.compile(r'\{(\w+)\}')
DAY = date(2026, 5, 2)  # a Saturday


class LanguagesTest(unittest.TestCase):
  def speak(self, lang):
    patcher = mock.patch.object(i18n, 'get_lang', return_value=lang)
    patcher.start()
    self.addCleanup(patcher.stop)

  def test_every_text_is_in_every_language(self):
    for lang in i18n.LANGUAGES[1:]:
      words = i18n.WORDS[lang]
      self.assertEqual([text for text in i18n.EN if not words.get(text)], [], lang)
      self.assertEqual([text for text in words if text not in i18n.EN], [], lang)
      for text, said in words.items():  # English has the captain's {title}, Greek its cases
        self.assertEqual(
          sorted(set(BLANK.findall(said))), sorted(set(BLANK.findall(i18n.EN[text]))), said
        )

  def test_the_switch_has_them_all(self):
    self.assertEqual(tuple(row[0] for row in i18n.SWITCH), i18n.LANGUAGES)

  def test_a_text_not_translated_yet_shows_in_english(self):
    self.speak('da')
    with mock.patch.dict(i18n.EN, {'Καινούριο': 'Brand new'}):
      self.assertEqual(i18n.gettext('Καινούριο'), 'Brand new')
    self.assertEqual(i18n.gettext('Άγνωστο'), 'Άγνωστο')

  def test_dates(self):
    for lang, said in (
      (
        'el',
        ['2 Μαΐου 2026', 'Σάββατο 2 Μαΐου', '2 Μαΐου', '2 Μάι 26', '2 Μάι', 'Σάββατο 2 Μαΐου 2026'],
      ),
      (
        'en',
        ['2 May 2026', 'Saturday 2 May', '2 May', '2 May 26', '2 May', 'Saturday 2 May 2026'],
      ),
      (
        'es',
        [
          '2 de mayo de 2026',
          'sábado 2 de mayo',
          '2 de mayo',
          '2 may 26',
          '2 may',
          'sábado 2 de mayo de 2026',
        ],
      ),
      (
        'da',
        ['2. maj 2026', 'lørdag 2. maj', '2. maj', '2. maj 26', '2. maj', 'lørdag 2. maj 2026'],
      ),
    ):
      with self.subTest(lang):
        self.speak(lang)
        styles = ('long', 'weekday', 'day', 'short', 'tiny', 'full')
        self.assertEqual([i18n.format_date(DAY, style) for style in styles], said)

  def test_numbers(self):
    for lang, said in (
      ('el', ['1.504', '21.504', '1.234.567', '-21,4']),
      ('en', ['1,504', '21,504', '1,234,567', '-21.4']),
      ('es', ['1504', '21.504', '1.234.567', '-21,4']),
      ('da', ['1.504', '21.504', '1.234.567', '-21,4']),
    ):
      with self.subTest(lang):
        self.speak(lang)
        numbers = ((1504, 0), (21504, 0), (1234567, 0), (-21.4, 1))
        self.assertEqual([i18n.format_number(*number) for number in numbers], said)


if __name__ == '__main__':
  unittest.main()
