"""Tests for main/assets.py: links to the files Vite built."""

import json
import os
import sys
import tempfile
import unittest

# config reads this once, when it is first imported: see tests/app_test.py.
os.environ['POURES_TESTING'] = '1'
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'main'))

import assets  # noqa: E402

MANIFEST = {
  'main.js': {
    'file': 'assets/main-Dh2lqWsG.js',
    'isEntry': True,
    'assets': ['assets/inter-greek-opsz-normal-BM0NlUE_.woff2', 'assets/gr-C5PU0p9p.svg'],
  },
  'style.css': {'file': 'assets/style-3dO-8SOu.css', 'src': 'style.css'},
}


class AssetsTest(unittest.TestCase):
  def setUp(self):
    handle, self.path = tempfile.mkstemp(suffix='.json')
    with os.fdopen(handle, 'w') as manifest:
      json.dump(MANIFEST, manifest)
    self.saved = assets.MANIFEST
    assets.MANIFEST = self.path
    assets._manifest.cache_clear()

  def tearDown(self):
    assets.MANIFEST = self.saved
    assets._manifest.cache_clear()
    os.remove(self.path)

  def test_entries(self):
    self.assertEqual(assets.asset('main.js'), '/p/dist/assets/main-Dh2lqWsG.js')
    self.assertEqual(assets.asset('style.css'), '/p/dist/assets/style-3dO-8SOu.css')

  def test_file_an_entry_pulls_in(self):
    self.assertEqual(
      assets.asset('inter-greek-opsz-normal'),
      '/p/dist/assets/inter-greek-opsz-normal-BM0NlUE_.woff2',
    )

  def test_unknown_or_no_manifest(self):
    self.assertEqual(assets.asset('nope.js'), '/p/dist/nope.js')
    assets.MANIFEST = '/no/such/manifest.json'
    self.assertEqual(assets.asset('main.js'), '/p/dist/main.js')


if __name__ == '__main__':
  unittest.main()
