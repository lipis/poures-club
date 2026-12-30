"""What iOS calls the buttons of an installation, in the languages that we need."""

import os
import plistlib
import subprocess
import sys

root = sys.argv[1]
WANTED = {'Add to Home Screen', 'Open as Web App', 'View More', 'Page Menu', 'Edit Actions'}
LANGS = ('en', 'el', 'es', 'da', 'de', 'nl', 'fr', 'it', 'sv', 'es_419', 'en_GB')


def tables(path):
  try:
    with open(path, 'rb') as table:
      data = plistlib.load(table)
  except Exception:
    return {}
  if path.endswith('.loctable'):
    return {lang: words for lang, words in data.items() if isinstance(words, dict)}
  return {}


found = subprocess.run(
  ['grep', '-rlaF', 'Add to Home Screen', root + '/System/Library', root + '/Applications'],
  capture_output=True, text=True,
).stdout.split('\n')
print('LAB files', len(found))
for path in sorted(filter(None, found)):
  print('LAB file', path.replace(root, ''))
  words = tables(path)
  english = words.get('en') or words.get('English') or {}
  for key, text in english.items():
    if text in WANTED or (isinstance(text, str) and text in ('Add', 'Share', 'More')):
      print('LAB words %s | %s' % (key, text))
      print('LAB    ', '; '.join('%s=%s' % (lang, words[lang].get(key)) for lang in LANGS if lang in words))
