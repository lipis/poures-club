"""What iOS calls the buttons of an installation, in the languages that we need. Only in the
files of Safari and of the share sheet: the whole system takes too long to read."""

import glob
import plistlib
import sys
import time

root = sys.argv[1]
STARTED = time.time()
WANTED = {'Add to Home Screen', 'View More', 'Page Menu', 'Share', 'Add', 'Open as Web App', 'More', 'Notifications', 'Allow'}
LANGS = ('en', 'el', 'es', 'es_419', 'da', 'de', 'nl', 'fr', 'it', 'sv', 'nb', 'no', 'pt', 'pt_PT', 'pl', 'bg', 'ro', 'tr', 'ru', 'uk')
PLACES = (
  'Applications/MobileSafari.app', 'System/Library/PrivateFrameworks/SafariShared.framework',
  'System/Library/PrivateFrameworks/SafariCore.framework', 'System/Library/PrivateFrameworks/MobileSafari*.framework',
  'System/Library/PrivateFrameworks/SharingUI*.framework', 'System/Library/PrivateFrameworks/ShareSheet*.framework',
  'System/Library/Frameworks/UIKit.framework', 'System/Library/PrivateFrameworks/UIKitCore.framework',
  'System/Library/PrivateFrameworks/WebUI.framework', 'System/Library/PrivateFrameworks/WebApp*.framework',
  'Applications/ShareSheet*.app', 'Applications/SharingUI*.app', 'Applications/Web*.app', 'Applications/Sharing*.app',
)


def tables(path):
  try:
    with open(path, 'rb') as table:
      return {lang: words for lang, words in plistlib.load(table).items() if isinstance(words, dict)}
  except Exception:
    return {}


seen = set()
for place in PLACES:
  for path in sorted(glob.glob('%s/%s/**/*.loctable' % (root, place), recursive=True)):
    if time.time() - STARTED > 60:
      sys.exit('LAB strings: a minute is enough')
    words = tables(path)
    for key, text in (words.get('en') or {}).items():
      if text not in WANTED:
        continue
      said = '; '.join('%s=%s' % (lang, words[lang].get(key)) for lang in LANGS if lang in words)
      if (text, said) not in seen:
        seen.add((text, said))
        print('LAB words %s | %s | %s\nLAB     %s' % (path.split('/')[-1], key[:60], text, said))
print('LAB strings took %.0f seconds' % (time.time() - STARTED))
