"""The app on an iPhone (/app/, app.html).

A page can't install itself there, and the share sheet that a page opens has no Add to Home
Screen. It is only in Safari's own, behind View More, and since iOS 26 that is behind one
more button. So the page shows the buttons themselves, in the order that they are tapped
and with the names that this iPhone has for them. A phone is often in another language than
the site is read in, and then nobody finds "Κοινή χρήση". They are on the upper half of the
screen, because the first lists of the phone open over the lower one, and a potato stands
over the place of the first.

guide() works out which buttons, from what the browser says about itself.

The last step is in the app itself, because an iPhone has notifications nowhere else: the
first time that it opens from its icon with them off, it asks for them over the page
(bit/app_last.html). They need to know whose they are, and /app/ starts with signing in,
because that is one tap in Safari and then goes along to the app (app_key.py). Whoever isn't
in there all the same is asked for that first."""

import re
from collections import namedtuple

# What iOS calls its buttons, by the language of the phone: out of the files of iOS 26 and 27
# (Safari and its share sheet), letter for letter.
Names = namedtuple('Names', 'share more add_to add')
NAMES = {
  'en': Names('Share', 'View More', 'Add to Home Screen', 'Add'),
  'el': Names('Κοινή χρήση', 'Προβολή περισσότερων', 'Προσθήκη στην οθόνη Αφετηρίας', 'Προσθήκη'),
  'bg': Names('Сподели', 'Покажи повече', 'Добави към Начален екран', 'Добави'),
  'da': Names('Del', 'Se mere', 'Føj til hjemmeskærm', 'Tilføj'),
  'de': Names('Teilen', 'Mehr anzeigen', 'Zum Home-Bildschirm', 'Hinzufügen'),
  'es': Names('Compartir', 'Ver más', 'Añadir a pantalla de inicio', 'Añadir'),
  'fr': Names('Partager', 'En voir plus', 'Sur l’écran d’accueil', 'Ajouter'),
  'it': Names('Condividi', 'Visualizza altro', 'Aggiungi alla schermata Home', 'Aggiungi'),
  'nb': Names('Del', 'Vis mer', 'Legg til på Hjem-skjerm', 'Legg til'),
  'nl': Names('Deel', 'Toon meer', 'Zet op beginscherm', 'Voeg toe'),
  'pl': Names('Udostępnij', 'Pokaż więcej', 'Do ekranu głównego', 'Dodaj'),
  'pt': Names('Partilhar', 'Ver mais', 'Adicionar ao ecrã principal', 'Adicionar'),
  'ro': Names('Partajați', 'Afișați mai multe', 'Adăugați la ecranul principal', 'Adăugați'),
  'ru': Names('Поделиться', 'Показать больше', 'Добавить на экран «Домой»', 'Добавить'),
  'sv': Names('Dela', 'Visa mer', 'Lägg till på hemskärmen', 'Lägg till'),
  'tr': Names('Paylaş', 'Daha Fazla', 'Ana Ekrana Ekle', 'Ekle'),
  'uk': Names('Поширити', 'Переглянути ще', 'На Початковий екран', 'Додати'),
}

# menu: the button that Share is behind, if there is one. place: where the first button
# is on the screen, when that is certain. folded: the list of Share opens with only its first
# few, and Add to Home Screen is behind View More.
Guide = namedtuple('Guide', 'browser menu place folded names')

# The browsers inside other apps, which can't install anything. Theirs have no
# "Safari/" in what they say, and these few have it. Our own app has it too.
INSIDE = re.compile(r'FBAN|FBAV|Instagram|GSA/|LinkedInApp|Snapchat|TikTok|Twitter|Line/')


def browser_of(agent):
  """safari, chrome, other, inside (another app), or '' when it is no iPhone."""
  if not re.search(r'iPhone|iPod', agent):
    return ''
  if 'Safari/' not in agent or INSIDE.search(agent):
    return 'inside'
  if 'CriOS/' in agent:
    return 'chrome'
  return 'safari' if 'Version/' in agent and 'EdgiOS/' not in agent else 'other'


def maybe_app(agent):
  """Could this be the app from the Home Screen? It says the same about itself as Safari, and
  an iPad says that it is a Mac, so app-guide.ts has the last word."""
  return bool(re.search(r'iPhone|iPod|iPad|Macintosh(?!.*(Chrome|Firefox)/)', agent))


def safari_of(agent):
  """The version of Safari. The iOS that it says it runs on has stopped at 18."""
  found = re.search(r'Version/(\d+)', agent)
  return int(found[1]) if found else 0


def names_for(languages):
  """The names in the first language of the phone, and in English for one that isn't here."""
  first = next(iter(languages), '') or ''
  return NAMES.get(first.replace('_', '-').split('-')[0].lower(), NAMES['en'])


def guide(agent, languages):
  """languages: the ones that the browser asks for, the phone's own first."""
  browser, version = browser_of(agent), safari_of(agent)
  menu = place = ''
  if browser == 'safari':
    menu = 'lines' if version >= 27 else 'dots' if version == 26 else ''
    place = {'lines': 'left', 'dots': 'right'}.get(menu, 'middle')
  return Guide(browser, menu, place, bool(menu), names_for(languages))
