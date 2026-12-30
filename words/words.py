"""What the share sheet calls its "View More" in each language: the name is in its code, so
here is every text of its tables that has to do with more."""

import glob
import os
import plistlib
import re
import sys

root = sys.argv[1]
LANGS = ('en', 'el', 'es', 'es_419', 'da', 'de', 'nl', 'fr', 'it', 'sv', 'nb', 'no', 'pt', 'pt_BR', 'pt_PT', 'pl', 'bg', 'ro', 'tr', 'ru', 'uk')
PLACES = ('ShareSheet', 'SharingUI', 'SharingUIServices', 'Sharing', 'ShareSheetUI')


def read(path):
  try:
    with open(path, 'rb') as file:
      return plistlib.load(file)
  except Exception:
    return {}


for name in PLACES:
  for folder in glob.glob('%s/System/Library/*Frameworks/%s.framework' % (root, name)):
    tables = sorted({os.path.basename(path) for path in glob.glob(folder + '/*.lproj/*')})
    print('LAB %s: %s' % (folder[len(root):], ', '.join(tables)[:600]))
    for table in tables:
      words = {lang: read('%s/%s.lproj/%s' % (folder, lang, table)) for lang in LANGS}
      keys = {key for table in words.values() for key in table}
      for key in sorted(keys):
        said = {lang: words[lang].get(key) for lang in LANGS if isinstance(words[lang].get(key), str)}
        text = '%s %s' % (key, said.get('en', ''))
        if re.search(r'view.?more|\bmore\b|expand', text, re.I) and len(text) < 120:
          print('LAB words %s %s | %s\nLAB     %s' % (name, table, key, '; '.join('%s=%s' % one for one in said.items())))
