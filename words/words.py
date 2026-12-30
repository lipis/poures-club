"""What iOS calls the buttons of an installation, in many languages.

First it finds the files that have the English names in them, with grep and with a limit on
the time, and then it reads the same keys in every language, from a .loctable or from the
.strings next to it."""

import glob
import os
import plistlib
import subprocess
import sys
import time

root = sys.argv[1]
STARTED = time.time()
WANTED = {'Add to Home Screen', 'View More', 'Page Menu', 'Share', 'Add', 'Open as Web App', 'More', 'Notifications', 'Allow'}
RARE = ('Add to Home Screen', 'View More', 'Page Menu', 'Open as Web App')
LANGS = ('el', 'es', 'es_419', 'da', 'de', 'nl', 'fr', 'it', 'sv', 'nb', 'no', 'pt', 'pt_BR', 'pt_PT', 'pl', 'bg', 'ro', 'tr', 'ru', 'uk', 'sr', 'sq')


def spent():
  return time.time() - STARTED


def patterns():
  # The names are saved as plain text, or in two bytes for each letter.
  for name in RARE:
    yield name.encode()
    yield name.encode('utf-16-be')
    yield name.encode('utf-16-le')


def read(path):
  try:
    with open(path, 'rb') as file:
      return plistlib.load(file)
  except Exception:
    out = subprocess.run(['plutil', '-convert', 'xml1', '-o', '-', path], capture_output=True).stdout
    try:
      return plistlib.loads(out)
    except Exception:
      return {}


kinds = {}
files = []
find = subprocess.Popen(
  ['find', root, '-type', 'f', '(', '-name', '*.loctable', '-o', '-path', '*/en.lproj/*.strings', '-o', '-path', '*/English.lproj/*.strings', ')', '-print0'],
  stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
)
for path in find.communicate(timeout=200)[0].split(b'\0'):
  if path:
    path = path.decode()
    files.append(path)
    kinds[path.rsplit('.', 1)[-1]] = kinds.get(path.rsplit('.', 1)[-1], 0) + 1
print('LAB files', kinds, 'in %.0f seconds' % spent(), flush=True)

# What Safari and the share sheet are made of, first.
files.sort(key=lambda path: not any(word in path for word in ('Safari', 'Share', 'Sharing', 'WebUI', 'WebApp', 'Web.app', 'UIKit', 'Preferences', 'Settings')))
found = []
wanted = list(patterns())
for n, path in enumerate(files):
  if spent() > 330:
    print('LAB stopped after %d of %d files' % (n, len(files)))
    break
  try:
    with open(path, 'rb') as file:
      data = file.read()
  except OSError:
    continue
  if any(one in data for one in wanted):
    found.append(path)
print('LAB %d of %d files have them, %.0f seconds' % (len(found), len(files), spent()), flush=True)

seen = set()
for path in found:
  if path.endswith('.loctable'):
    table = {lang: words for lang, words in read(path).items() if isinstance(words, dict)}
  else:
    folder, name = os.path.dirname(os.path.dirname(path)), os.path.basename(path)
    table = {'en': read(path)}
    for lang in LANGS:
      if os.path.exists('%s/%s.lproj/%s' % (folder, lang, name)):
        table[lang] = read('%s/%s.lproj/%s' % (folder, lang, name))
  for key, text in (table.get('en') or {}).items():
    if not isinstance(text, str) or text not in WANTED:
      continue
    said = '; '.join('%s=%s' % (lang, table[lang].get(key)) for lang in LANGS if lang in table)
    if (text, said) in seen:
      continue
    seen.add((text, said))
    print('LAB words %s | %s | %s' % (path[len(root) + 1:][-90:], str(key)[:60], text))
    print('LAB     %s' % said)
print('LAB words took %.0f seconds' % spent())
