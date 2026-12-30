"""What an Instagram name is, what they answered and who gets a tag (instagram.py)."""

import os
import sys
import types
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'main'))

import instagram  # noqa: E402


def member(key, name='', no=False):
  return types.SimpleNamespace(key=key, instagram=name, instagram_no=no)


class InstagramTest(unittest.TestCase):
  def test_a_name_however_they_typed_it(self):
    for typed, name in (
      ('neo', 'neo'),
      ('@Neo', 'neo'),
      ('  @ The.One_99\n', 'the.one_99'),
      ('_neo_', '_neo_'),
      ('x' * 30, 'x' * 30),
      # Only in a link is this the start of a photo.
      ('p', 'p'),
      ('https://www.instagram.com/The.One/', 'the.one'),
      ('http://instagram.com/neo', 'neo'),
      ('instagram.com/@neo?hl=el', 'neo'),
      ('https://www.instagram.com/neo?igsh=MWQ1ZGUxMzBkMA==&utm_source=qr', 'neo'),
      ('https://www.instagram.com/stories/neo/3141592653/', 'neo'),
      ('Follow me! Username: neo\nhttps://www.instagram.com/neo?igsh=abc', 'neo'),
    ):
      with self.subTest(typed=typed):
        self.assertEqual(instagram.clean(typed), name)

  def test_what_is_no_name(self):
    for typed in (
      None,
      '',
      ' @ ',
      'the one',
      'the-one',
      'Νίο',
      '.neo',
      'neo.',
      'the..one',
      'neo@example.com',
      'x' * 31,
      'https://www.instagram.com/',
      'https://www.instagram.com/p/C1a2b3c4d5e/',
      'https://www.instagram.com/reel/C1a2b3c4d5e/?igsh=abc',
      'https://example.com/neo',
      '<b>neo</b>',
    ):
      with self.subTest(typed=typed), self.assertRaises(ValueError):
        instagram.clean(typed)

  def test_the_page_of_a_name(self):
    self.assertEqual(instagram.url('the.one'), 'https://www.instagram.com/the.one/')
    self.assertEqual(instagram.clean(instagram.url('the.one')), 'the.one')

  def test_an_empty_field_is_a_no_only_from_whoever_had_answered(self):
    for user_db, typed, says_no in (
      (member(1), '', False),
      (member(1), 'neo', False),
      (member(1, 'neo'), '', True),
      (member(1, 'neo'), 'the.one', False),
      (member(1, no=True), '', True),
      (member(1, no=True), 'neo', False),
    ):
      with self.subTest(user_db=user_db, typed=typed):
        self.assertEqual(instagram.says_no(user_db, typed), says_no)

  def test_a_tag_is_for_whoever_said_yes(self):
    neo, trinity, tank = member(1, 'neo'), member(2, 'trinity'), member(3)
    self.assertEqual(instagram.tags([neo, tank, None, trinity]), ['@neo', '@trinity'])
    # Nobody tags themselves, or somebody twice.
    self.assertEqual(instagram.tags([neo, trinity, neo], neo), ['@trinity'])
    self.assertEqual(instagram.tags([trinity, trinity], tank), ['@trinity'])
    self.assertEqual(instagram.tags([tank]), [])


if __name__ == '__main__':
  unittest.main()
