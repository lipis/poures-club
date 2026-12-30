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

  def test_every_text_can_be_filled_in(self):
    for lang, words in i18n.WORDS.items():
      for said in words.values():
        for _name, forms in i18n.FORMS.findall(said):
          self.assertIn(len(forms.split('|')), (3, 4), said)
        blanks = {name: 5 for name in BLANK.findall(said)}
        self.assertNotRegex(i18n.filled(said, blanks), r'[{}]|\w\|\w', lang)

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
      (
        'ru',
        ['2 мая 2026', 'суббота, 2 мая', '2 мая', '2 мая 26', '2 мая', 'суббота, 2 мая 2026'],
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
      ('ru', ['1\xa0504', '21\xa0504', '1\xa0234\xa0567', '-21,4']),
    ):
      with self.subTest(lang):
        self.speak(lang)
        numbers = ((1504, 0), (21504, 0), (1234567, 0), (-21.4, 1))
        self.assertEqual([i18n.format_number(*number) for number in numbers], said)

  def test_a_russian_word_goes_with_its_number(self):
    for word, numbers in (
      ('победа', (1, 21, 101, '1', '1\xa0501')),
      ('победы', (2, 4, 33, 1504, '1\xa0504', '21,4', 21.4, '3½', '+2')),
      ('побед', (0, 5, 11, 12, 14, 111, 20.0, '1\xa0500', '2–6', '12:30', None)),
    ):
      for number in numbers:
        self.assertEqual(i18n.form_of(number, 'победа|победы|побед'), word, number)
    self.speak('ru')
    self.assertEqual(i18n.gettext('{n} νίκες', n=22), '22 победы')
    self.assertEqual(
      [i18n.plural(n, 'νίκη', 'νίκες') for n in (1, 21, -3)], ['победа'] * 2 + ['победы']
    )
    self.assertEqual(i18n.gettext('μέρες', n=7), 'дней')
    self.assertEqual(i18n.gettext('μέρες'), 'дни')  # over a column of them
    self.assertEqual(i18n.counted('μέρα', 'μέρες'), ['день', 'дня', 'дней'])
    self.speak('da')
    self.assertEqual(i18n.counted('μέρα', 'μέρες'), ['dag', 'dage'])
    self.assertEqual(i18n.plural(21, 'νίκη', 'νίκες'), 'sejre')

  def test_russian_in_laws_by_whose_they_are(self):
    self.speak('ru')
    for sex, said in (
      ('m', 'Тёща'),
      ('f', 'Свекровь'),
      ('', 'Тёща / свекровь'),
      (None, 'Тёща / свекровь'),
    ):
      self.assertEqual(i18n.gettext('Πεθερά', sex=sex), said)


if __name__ == '__main__':
  unittest.main()
