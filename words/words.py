"""Where the share sheet has its "View More", and what it is in each language."""

import os
import plistlib
import subprocess
import sys
import time

root = sys.argv[1]
STARTED = time.time()
NAME = 'View More'
LANGS = ('en', 'el', 'es', 'es_419', 'da', 'de', 'nl', 'fr', 'it', 'sv', 'nb', 'no', 'pt', 'pt_BR', 'pt_PT', 'pl', 'bg', 'ro', 'tr', 'ru', 'uk')


def spent():
  return time.time() - STARTED


def read(path):
  try:
    with open(path, 'rb') as file:
      return plistlib.load(file)
  except Exception:
    return {}


def walk(words, inside=''):
  """Every text of a table, however deep."""
  for key, text in (words.items() if isinstance(words, dict) else enumerate(words)):
    where = '%s/%s' % (inside, key)
    if isinstance(text, (dict, list)):
      yield from walk(text, where)
    elif isinstance(text, str):
      yield where, text


names = subprocess.run(
  ['find', root, '-type', 'f', '-size', '-60000k', '(', '-ipath', '*shar*', '-o', '-ipath', '*activity*', '-o', '-ipath', '*uikit*', '-o', '-ipath', '*safari*', ')',
   '(', '-path', '*/en.lproj/*', '-o', '-path', '*/Base.lproj/*', '-o', '-not', '-path', '*.lproj/*', ')', '-not', '-name', '*.car', '-not', '-name', '*.png', '-print'],
  capture_output=True, text=True, timeout=150,
).stdout.splitlines()
print('LAB looks in %d files, %.0f seconds' % (len(names), spent()), flush=True)
want = (NAME.encode(), NAME.encode('utf-16-le'), NAME.encode('utf-16-be'), b'VIEW_MORE', b'ViewMore', b'viewMore')
hits = []
for path in names:
  if spent() > 300:
    print('LAB stopped')
    break
  try:
    with open(path, 'rb') as file:
      data = file.read()
  except OSError:
    continue
  found = [one for one in want if one in data]
  if found:
    hits.append(path)
    print('LAB has %s: %s (%d KB)' % (sorted({one.decode('latin-1').replace('\0', '') for one in found}), path[len(root):], len(data) // 1024), flush=True)
for path in hits:
  if '/en.lproj/' not in path:
    continue
  keys = [key for key, text in walk(read(path)) if NAME in text]
  for key in keys:
    said = []
    for lang in LANGS:
      other = dict(walk(read(path.replace('/en.lproj/', '/%s.lproj/' % lang))))
      if key in other:
        said.append('%s=%s' % (lang, other[key]))
    print('LAB words %s | %s\nLAB     %s' % (path[-90:], key[:90], '; '.join(said)))
print('LAB words took %.0f seconds' % spent())
