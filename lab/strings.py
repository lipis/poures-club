"""What iOS calls the buttons of an install, in every language it has."""

import json
import os
import plistlib
import subprocess
import sys

root, out = sys.argv[1:3]
WANTED = {'Add to Home Screen', 'Open as Web App', 'View More', 'Page Menu'}
LANGS = {}


def tables(path):
  try:
    with open(path, 'rb') as table:
      data = plistlib.load(table)
  except Exception:
    return {}
  if path.endswith('.loctable'):
    return {lang: words for lang, words in data.items() if isinstance(words, dict)}
  return {os.path.basename(os.path.dirname(path)).replace('.lproj', ''): data}


files = set()
for wanted in WANTED:
  found = subprocess.run(
    ['grep', '-rlF', wanted, root + '/System/Library', root + '/Applications', '--include=*.loctable', '--include=*.strings'],
    capture_output=True, text=True,
  ).stdout.split('\n')
  files |= {path for path in found if path}
for path in sorted(files):
  words = tables(path)
  english = words.get('en') or words.get('English') or {}
  for key, text in english.items():
    if text in WANTED:
      LANGS['%s | %s | %s' % (path.replace(root, ''), key, text)] = {
        lang: table.get(key) for lang, table in sorted(words.items()) if isinstance(table.get(key), str)
      }
with open(out, 'w') as file:
  json.dump(LANGS, file, ensure_ascii=False, indent=1)
print(len(files), 'files', len(LANGS), 'texts')
