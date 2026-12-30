"""Greek names in Latin letters, the way Greeks write them themselves and the way it
is on their passports (ELOT 743): Δημήτρης is dimitris. unidecode reads them letter
by letter, as in ancient Greek: demetres.

Plain module: no App Engine imports.
"""

import re
import unicodedata

from unidecode import unidecode

_LETTERS = str.maketrans(
  dict(
    zip('αβγδεζηικλμνξοπρσςτυφω', 'avgdeziiklmnxoprsstyfo', strict=True),
    θ='th',
    χ='ch',
    ψ='ps',
  )
)
# What two letters together say. The rest go one by one.
_PAIRS = [
  (r'(?<=[αεη])υ(?=[θκξπσςτφχψ]|\b)', 'f'),  # Λευτέρης: lefteris
  (r'(?<=[αεη])υ', 'v'),  # Σταύρος: stavros
  ('ου', 'ou'),
  ('γ(?=[γξχ])', 'n'),  # Άγγελος: angelos
  (r'\bμπ|μπ\b', 'b'),  # Μπάμπης: bampis
]
# One name, many ways to write it: Γιάννης, Giannis, Yannis, Yiannis. In this order.
_SAME = [
  ('ph', 'f'),
  ('th', 't'),
  ('ch|kh|ks|h', 'x'),
  ('c', 'k'),
  ('w', 'o'),
  ('(?<=[ae])u', 'v'),
  ('ou', 'u'),
  ('ei|oi|y', 'i'),
  ('gi(?=[aeou])', 'i'),
  ('mp|mb|b|f', 'v'),
  ('nt', 'd'),
  ('gk|gg|ng', 'g'),
  (r'(.)\1+', r'\1'),
]


# For vocative(). Some names don't go by its rule, and some only when they lost their accent.
_SYLLABLE = re.compile('[αεο][ιί]|[αεο][υύ]|υ[ιί]|[αεηιουωάέήίόύώϊϋΐΰ]')
_CALLED = {'stelios': 'ο', 'alekos': 'ο', 'kyriakos': 'ο', 'marinos': 'ο', 'konstantinos': 'ε'}


def _all(rules, text):
  for old, new in rules:
    text = re.sub(old, new, text)
  return text


def latin(text):
  """'Χρήστος Μπάμπης' -> 'christos bampis'. Any other alphabet in Latin too."""
  text = unicodedata.normalize('NFD', text.lower())
  text = ''.join(c for c in text if not unicodedata.combining(c))
  return unidecode(_all(_PAIRS, text).translate(_LETTERS)).lower()


# A Greek letter with what is over it, taken apart.
_ACCENTS = re.compile('([\u0370-\u03ff])[\u0300-\u036f]+')


def capitals(text):
  """Greek capitals drop the accents (Παίκτης -> ΠΑΙΚΤΗΣ), the others keep theirs (año ->
  AÑO)."""
  text = _ACCENTS.sub(r'\1', unicodedata.normalize('NFD', text))
  text = unicodedata.normalize('NFC', text)
  if 'ı' in text or 'İ' in text:  # a Turkish i keeps its dot (İznik -> İZNİK)
    text = text.replace('i', 'İ')
  return text.upper()


def shown(name, lang):
  """A Greek name in a text of that language: 'Χορτιάτης' is Chortiatis in all the others."""
  return latin(name).title() if lang != 'el' and re.search('[α-ω]', name.lower()) else name


def vocative(name):
  """How we call somebody: 'Νίκος' -> 'Νίκο', 'Αλέξανδρος' -> 'Αλέξανδρε', 'Γιάννης' -> 'Γιάννη'.
  Also when it was typed without the accent. Every other name stays as it is."""
  if re.search('[αάέηήιύ]ς$', name):
    return name[:-1]
  if re.search('ός$', name):
    return name[:-2] + 'έ'
  if not re.search('ος$', name):
    return name
  syllables = _SYLLABLE.findall(re.sub('^γι(?=[αεοωάέόώ])', 'γ', name.lower()))
  # The accent is right before the end: in a name of two syllables it always is.
  near = len(syllables) < 3 or re.search('[άέήίόύώΐΰ]', syllables[-2])
  return name[:-2] + _CALLED.get(latin(name), 'ο' if near else 'ε')


def sounds(text):
  """The words of a name, the same however each is written. For telling whether two
  are the same, never to be shown."""
  return frozenset(_all(_SAME, word) for word in re.findall('[a-z0-9]+', latin(text)))
