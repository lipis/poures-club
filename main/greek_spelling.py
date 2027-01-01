"""The name of whoever signs up, as we would write it.

Google has whatever somebody once typed: Giorgos Papadopoulos, ΓΙΩΡΓΟΣ ΠΑΠΑΔΟΠΟΥΛΟΣ,
giwrgos papadopoulos. Here all of them are Γιώργος Παπαδόπουλος. They change it whenever
they like, and it is done only once, when the account is made (auth/google.py).

Names and surnames that we know (greek_names.py) have their own spelling. The other surnames
get the start of one that we know and the ending that it sounds like (-ίδης, -άκης,
-όπουλος), and what is left goes letter by letter, which is a guess.

A name stays in Latin letters when it isn't Greek. How sure we have to be depends on where
they sign up from, which App Engine says with every request and nobody keeps:

* From Greece and Cyprus, a first name that we know and a surname that could be Greek. George
  is one of us there.
* From anywhere else, or when we can't tell, nobody is called George, and one of the two has to
  be Greek beyond doubt: Giorgos Markou and Maria Papadopoulou, and not Maria Rossi.

Plain module: no App Engine imports.
"""

import functools
import re
import unicodedata

import greek
import greek_names

AT_HOME = {'gr', 'cy'}

# Endings of surnames: how they sound in Latin letters, and how they are written. The first
# that fits. Nobody but Greeks has these.
_ENDINGS = [
  ('opoulos', 'όπουλος'),
  ('opoulou', 'οπούλου'),
  ('aidis', 'αΐδης'),
  ('aidou', 'αΐδου'),
  ('iadis', 'ιάδης'),
  ('iadou', 'ιάδου'),
  ('idis', 'ίδης'),
  ('idou', 'ίδου'),
  ('akis', 'άκης'),
  ('aki', 'άκη'),
  ('akos', 'άκος'),
  ('akou', 'άκου'),
  ('oglou', 'όγλου'),
  ('atos', 'άτος'),
  ('atou', 'άτου'),
  ('iotis', 'ιώτης'),
  ('ioti', 'ιώτη'),
  ('itis', 'ίτης'),
  ('oudis', 'ούδης'),
  ('oudi', 'ούδη'),
  ('oulis', 'ούλης'),
  ('ouli', 'ούλη'),
  ('oulas', 'ούλας'),
  ('eas', 'έας'),
  ('iou', 'ίου'),
]
# The rest that a Greek surname may end in, and others may too.
_MAYBE = {'os': 'ος', 'ou': 'ου', 'is': 'ης', 'as': 'ας', 'es': 'ες'}
# Only after a first name that nobody else has: Ivanova and Rossi end in them too.
_HARDLY = {'a': 'α', 'i': 'η', 'o': 'ο'}
# They end like ours, and are from elsewhere.
_FOREIGN = set(
  """santos ramos campos matos barros rios bastos vasconcelos dos carlos marcos lopes gomes
  fernandes rodrigues alves nunes mendes pires soares tavares marques torres flores reyes morales
  dias vargas rojas salas casas cardenas contreras freitas thomas lucas douglas nicolas dumas
  davis harris morris lewis ellis willis francis curtis travis dennis norris louis collis
  jones hughes james myers holmes stokes yates barnes charles hayes haynes jonas""".split()
)
# First names that are ours and everybody else's.
_ANYWHERE = set(
  """maria anna marina eva sofia christina elena alexandra diana natasa natalia valentina tatiana
  stella viktoria daniela angela tina nina lina rita sonia lena lila lia nadia katia olga vera
  martha veronika monika petra marianna paulina melina roza laura lydia klara tzeni dora helena
  david daniel thomas marko markos martin marios andreas alexis alexandros philippos leonidas
  adam iosif simos emanouil gabriel raphael samouil sebastianos roman maximos viktor""".split()
)
# In the middle of a name from elsewhere, with a small letter.
_SMALL = set('van von der den de da di del della la le dos du af av ter bin al el y e'.split())
# What goes in front of a surname, with one of its own after it.
_FRONTS = {
  'papa': 'παπα',
  'kara': 'καρα',
  'chatzi': 'χατζη',
  'hatzi': 'χατζη',
  'xatzi': 'χατζη',
  'konto': 'κοντο',
  'mastro': 'μαστρο',
}
# Latin letters, the longest first: what each one most likely is.
_LETTERS = [
  (r'^mp|^b', 'μπ'),
  (r'^nt', 'ντ'),
  (r'^x(?=[raeio])|ch|kh|h', 'χ'),
  ('th|8', 'θ'),
  ('ph|f', 'φ'),
  ('ps', 'ψ'),
  ('ks|x', 'ξ'),
  ('ou|u', 'ου'),
  ('av(?=[θκξπσςτφχψkpst])|au|af(?=[kpst])', 'αυ'),
  ('ev(?=[θκξπσςτφχψkpst])|eu|ef(?=[kpst])', 'ευ'),
  ('mp|mb', 'μπ'),
  ('nt|nd', 'ντ'),
  ('ng|gg', 'γγ'),
  ('gk', 'γκ'),
  ('tz|j', 'τζ'),
  ('y(?=[aeiou])', 'γι'),
]
_ONE_BY_ONE = str.maketrans('abcdefgiklmnopqrstvwyz', 'αβκδεφγικλμνοπκρστβωυζ')
_VOWELS = re.compile('ου|αι|ει|οι|[αεηιουω]')
_ACCENTED = str.maketrans('αεηιουω', 'άέήίόύώ')
_STARTS = 4  # letters that two surnames have to share, for the one to tell about the other


###############################################################################
# What we know
###############################################################################
def _bare(text):
  """Small letters with nothing over them: how we look up what came without accents."""
  text = unicodedata.normalize('NFD', text.lower())
  text = ''.join(c for c in text if not unicodedata.combining(c))
  return text.replace('ς', 's').replace('σ', 's')


def _sound(word):
  """How a name sounds. greek.sounds() has one letter for β, φ and μπ, which is fine for telling
  whether two are the same and not for picking one, so here those of a name are next to it."""
  text = re.sub('(?<=[ae])[uvfy]', '', greek.latin(word)).replace('ph', 'f')
  lips = re.sub('[^bvf]', '', re.sub('mp|mb', 'b', text))
  return ''.join(sorted(greek.sounds(word))), lips


def _by_looks(word):
  """An h is a χ, or an η for whoever writes by the looks, as in Dhmhtrhs and Nikh. Then it has
  no vowel after it."""
  word = re.sub('th(?=[aeiouwyrlnm])', '8', word.lower())
  return re.sub('(?<![cp])h(?![aeiouwyr])', 'i', word).replace('8', 'th')


def _readings(word):
  """What to look up. A b may be a β: Basilis."""
  ways = [word.lower(), _by_looks(word)]
  return list(dict.fromkeys(ways + [way.replace('b', 'v') for way in ways]))


@functools.cache
def _known():
  """(first names, surnames, both as they are written): what each one is in Greek, by how it
  sounds and for the last one by its letters."""
  firsts, lasts, written = {}, {}, {}
  for name in (*greek_names.MEN, *greek_names.WOMEN):
    firsts.setdefault(_sound(name), name)
    written.setdefault(_bare(name), name)
  for name in greek_names.SURNAMES:
    lasts.setdefault(_sound(name), name)
    written.setdefault(_bare(name), name)
  for name in greek_names.SURNAMES:  # and those of the women, when theirs only loses the ς
    if re.search('[ηήαά]ς$', name):
      lasts.setdefault(_sound(name[:-1]), name[:-1])
      written.setdefault(_bare(name[:-1]), name[:-1])
  return firsts, lasts, written


@functools.cache
def _starts():
  """How the names we know start, by their Latin letters: {'dimit': 'δημητ'}."""
  found = {}
  for name in (*greek_names.MEN, *greek_names.WOMEN, *greek_names.SURNAMES):
    plain = _bare(name).replace('s', 'σ')
    for n in range(_STARTS, len(plain)):
      found.setdefault(greek.latin(plain[:n]), plain[:n])
  return found


def _look_up(known, word):
  return next((known[s] for s in map(_sound, _readings(word)) if s in known), None)


def _first(word):
  """A first name in Greek, or None."""
  return _look_up(_known()[0], word) or greek_names.ENGLISH.get(word.lower())


###############################################################################
# From Latin letters
###############################################################################
def _letters(text):
  """Letter by letter, with no accents."""
  for old, new in _LETTERS:
    text = re.sub(old, new, text)
  return re.sub(r'([^σλνμρ])\1+', r'\1', text.translate(_ONE_BY_ONE))


def _stem(text):
  """The start of a surname: as in one that we know, and the rest letter by letter."""
  for front, written in _FRONTS.items():
    if text.startswith(front) and len(text) > len(front) + 2:
      rest = _stem(text[len(front) :])
      return written + (re.sub('^ι', 'ϊ', rest) if written[-1] == 'α' else rest)
  for n in range(len(text), _STARTS - 1, -1):
    if text[:n] in _starts():
      return _starts()[text[:n]] + _letters(text[n:])
  return _letters(text)


def _accent(text):
  """An accent on the vowel before the last one, where most of them have it."""
  vowels = list(_VOWELS.finditer(text))
  if not vowels:
    return text
  at = vowels[-2 if len(vowels) > 1 else -1].end() - 1
  return text[:at] + text[at].translate(_ACCENTED) + text[at + 1 :]


def _surname(word, is_ours):
  """(a surname in Greek, whether nobody but a Greek has it), or (None, False). is_ours: so is
  the first name, and then the surname may look like less."""
  if word.lower() in _FOREIGN:
    return None, False
  known = _look_up(_known()[1], word)
  text = re.sub('ides$', 'idis', _by_looks(word))
  for ending, written in _ENDINGS:
    if text.endswith(ending) and len(text) > len(ending) + 1:
      return known or _title(_stem(text[: -len(ending)]) + written), True
  if known:
    return known, known[-1] in 'ςυ'
  for ending, written in (_MAYBE | _HARDLY if is_ours else _MAYBE).items():
    if text.endswith(ending) and len(text) > len(ending) + 2:
      return _title(_accent(_stem(text[: -len(ending)]) + written)), False
  return None, False


def _title(word):
  """Its first letter is a capital and the rest aren't, with the last s as it should be."""
  word = re.sub(r'σ\b', 'ς', word.lower())
  return word[:1].upper() + word[1:]


###############################################################################
# Names
###############################################################################
def _is_greek(word):
  return bool(re.search('[\u0370-\u03ff\u1f00-\u1fff]', word))


def _tidy(word):
  """A word that stays in its own alphabet, with the capitals it should have. McEnroe and van
  keep theirs: somebody thought about them."""
  if _is_greek(word):
    title = _title(word)
    if re.search('[άέήίόύώΐΰ]', title.lower()):
      return title
    return _known()[2].get(_bare(word)) or _with_accent(title)
  if word.isalpha() and (word.islower() or (word.isupper() and len(word) > 2)):
    return word.lower() if word in _SMALL else word[:1].upper() + word[1:].lower()
  return word


def _with_accent(title):
  """A surname in Greek that came without its accent, if its ending says where that goes."""
  for _latin, written in _ENDINGS:
    if _bare(title).endswith(_bare(written)) and len(title) > len(written) + 1:
      return title[: -len(written)] + written
  return title


def _convert(words, at_home):
  """The words of a name in Greek, or None when they aren't."""
  latin = [n for n, word in enumerate(words) if re.fullmatch('[A-Za-z83]+', word)]
  if any(n not in latin and not _is_greek(word) for n, word in enumerate(words)):
    return None
  firsts = {n: _first(words[n]) for n in latin if len(words[n]) > 1}
  by_sound = {n for n in latin if len(words[n]) > 1 and _look_up(_known()[0], words[n])}
  if len(words) == 1:
    return [firsts[0]] if at_home and firsts.get(0) else None

  # One of them is the first name, and it isn't always the first.
  given = next((n for n in range(len(words)) if firsts.get(n) or _is_greek(words[n])), None)
  if given is None:
    return None
  known = firsts.get(given) if given in by_sound else _known()[2].get(_bare(words[given]))
  is_ours = bool(known) and greek.latin(known) not in _ANYWHERE
  out, sure, surnames = list(words), _is_greek(words[given]), 0
  for n in latin:
    if n == given:
      out[n] = firsts[n]
    elif len(words[n]) == 1:
      out[n] = _letters(words[n].lower())[:1].upper() + '.'
    elif n < len(words) - 1 and firsts.get(n):  # a second first name
      out[n] = firsts[n]
    else:
      out[n], is_sure = _surname(words[n], is_ours)
      if not out[n]:
        return None
      sure, surnames = sure or is_sure, surnames + 1
  if at_home or _is_greek(words[given]):
    return out
  # A name we know by how it is written here, and something else that says so as well.
  return out if given in by_sound and (sure or (is_ours and surnames)) else None


def proper(name, country=None):
  """The name somebody signs up with, as we would write it. country: where they do it from,
  'GR', or None when we don't know."""
  name = ' '.join(unicodedata.normalize('NFC', name or '').split())
  if re.search(r'[\d_@]', name):
    return name  # not a name
  words = re.split(r'([\s-]+)', name.replace('.', ' ').strip())
  parts, gaps = words[::2], words[1::2]
  if not all(parts):
    return name
  at_home = (country or '').lower() in AT_HOME
  greek_parts = _convert(parts, at_home) if re.search('[A-Za-z]', name) else None
  if greek_parts is None and '.' in name:
    parts, gaps = name.split(' '), [' '] * name.count(' ')  # J. R. keeps its dots
  parts = [_tidy(part) for part in greek_parts or parts]
  gaps = [' ' if gap.isspace() else gap for gap in gaps] + ['']
  return ''.join(part + gap for part, gap in zip(parts, gaps, strict=True))


def first_name(name, given=''):
  """What to call them: their first name. given: the one that Google has, as it is there.
  Some write their surname first. All of the name, when it has only an initial."""
  words = [word for word in name.split() if len(word.strip('.')) > 1]
  if given and len(words) > 1:
    sounds = _sound(given.split()[0])
    for word in words:
      if _sound(word) == sounds:
        return word
  for word in words[:1] + words[-1:]:
    if _bare(word) in {_bare(known) for known in _known()[0].values()}:
      return word
  return words[0] if len(words) > 1 and name.startswith(words[0]) else name
