"""The signature on a file for a page that is made of one (main/page_file.py)."""

import base64
import os
import sys
import unittest
from unittest import mock

from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'main'))
import page_file  # noqa: E402

NOW = 1_800_000_000


def a_key():
  """(the private half, the public one)."""
  key = Ed25519PrivateKey.generate()
  halves = key.private_bytes_raw(), key.public_key().public_bytes_raw()
  return tuple(base64.b64encode(half).decode() for half in halves)


class PageFileTest(unittest.TestCase):
  def setUp(self):
    self.private, public = a_key()
    patch = mock.patch.object(page_file, 'PUBLIC_KEY', public)
    patch.start()
    self.addCleanup(patch.stop)

  def signed(self, page='band', raw=b'{}', about='Τι  νέο\nέχει', key=None, now=NOW):
    return page_file.headers(key or self.private, page, raw, about, now)

  def test_what_is_signed_can_be_read(self):
    at, about, digest = page_file.read('band', self.signed(), NOW + 60)
    self.assertEqual((at, about, len(digest)), (NOW, 'Τι νέο έχει', 64))
    self.assertTrue(all(value.isascii() for value in self.signed().values()))

  def test_nobody_else_can_sign(self):
    self.assertIsNone(page_file.read('band', self.signed(key=a_key()[0]), NOW))
    self.assertIsNone(page_file.read('band', {}, NOW))

  def test_a_signature_is_for_one_page_and_one_file_and_for_some_minutes(self):
    headers = self.signed()
    self.assertIsNone(page_file.read('champ', headers, NOW))
    for name, value in (
      ('X-File-At', str(NOW + 1)),
      ('X-File-At', 'now'),
      ('X-File-At', '9' * 5000),
      ('X-File-About', 'Another'),
      ('X-File-Digest', self.signed(raw=b'[]')['X-File-Digest']),
      ('X-File-Signature', '!'),
      ('X-File-Signature', ''),
    ):
      self.assertIsNone(page_file.read('band', headers | {name: value}, NOW), name)
    for late in (page_file.GOOD_FOR + 1, -page_file.GOOD_FOR - 1):
      self.assertIsNone(page_file.read('band', headers, NOW + late))

  def test_the_key_of_the_site_is_one(self):
    mock.patch.stopall()
    self.assertEqual(len(base64.b64decode(page_file.PUBLIC_KEY)), page_file.KEY_BYTES)


if __name__ == '__main__':
  unittest.main()
