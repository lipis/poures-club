"""The name of whoever signs up, as we would write it.

Google has whatever somebody once typed: Giorgos Papadopoulos, ΓΙΩΡΓΟΣ ΠΑΠΑΔΟΠΟΥΛΟΣ,
giwrgos papadopoulos. Here all of them are Γιώργος Παπαδόπουλος. They change it whenever
they like, and it is done only once, when the account is made (auth/google.py).

Names and surnames that we know (greek_names.py) have their own spelling. Any other surname is
spelled like most of those: an o is ο or ω as in the ones with the same letters around it, and
the accent goes where the ones with that ending have it. That is a guess: of those that we know,
three in four come out right when they are taken off the list, and most of the rest have only
their accent somewhere else. A first name that we don't know is never guessed.

A name stays in Latin letters when it isn't Greek. How sure we have to be depends on where
they sign up from, which App Engine says with every request and nobody keeps:

* From Greece and Cyprus, a first name that we know and a surname that could be Greek. George
  is one of us there.
* From anywhere else, or when we can't tell, nobody is called George, and one of the two has to
  be Greek beyond doubt: Giorgos Markou and Maria Papadopoulou, and not Maria Rossi.

Plain module: no App Engine imports.
"""

from collections import Counter
import functools
import re
import unicodedata

import greek
import greek_names

AT_HOME = {'gr', 'cy'}

# What a surname ends in: when nobody but a Greek has it, when others may have it too, and what
# is enough only after a first name that nobody else has. Ivanova and Rossi end in those.
_SURE = re.compile(
  '(?<=..)(opoul(os|ou)|i(a?)d([ie]s|ou)|ak(is|os|ou)|oglou|ato[su]|iotis?|itis|oudis?'
  '|oul(is?|as)|eas|iou|ous)$'
)
_MAYBE = re.compile('(?<=..)(o[su]|is|as|aki|tzi)$')
_HARDLY = re.compile('^(?!.*(c[^h]|[jq]))..+(es|[aio])$')
# They end like ours, and are from elsewhere.
_FOREIGN = set(
  """santos ramos campos matos barros rios bastos vasconcelos dos carlos marcos lopes gomes
  fernandes rodrigues alves nunes mendes pires soares tavares marques torres flores reyes morales
  dias vargas rojas salas casas cardenas contreras freitas thomas lucas douglas nicolas dumas
  benavides davis harris morris lewis ellis willis francis curtis travis dennis norris louis
  collis jones hughes james myers holmes stokes yates barnes charles hayes haynes jonas""".split()
)
# First names that are ours and everybody else's.
_ANYWHERE = set(
  """maria anna marina eva sofia christina elena alexandra diana natasa natalia valentina tatiana
  stella viktoria daniela angela tina nina lina rita sonia lena lila lia nadia katia olga vera
  martha veronika monika petra marianna paulina polina melina roza laura lydia klara tzeni dora
  helena ira ioulia antonia margarita xenia varvara sarra amalia anastasia evgenia david daniel
  daniil thomas marko markos martin marios andreas alexis alexandros philippos leonidas adam iosif
  simos emanouil gabriel raphael samouil sebastianos roman maximos viktor michail ilias symeon""".split()
)
# In the middle of a name from elsewhere, with a small letter.
_SMALL = set('van von der den de da di del della la le dos du af av ter bin al el y e'.split())
# Latin letters, two that go together first. The x stays, for _spell() to say what it is.
_LETTERS = [
  ('th', 'θ'),
  ('ph', 'φ'),
  ('ch|kh|h', 'χ'),
  ('ps', 'ψ'),
  ('ks', 'ξ'),
  ('mp|mb|b', 'μπ'),
  ('nt', 'ντ'),
  ('nd', 'νδ'),
  ('gg|ng', 'γγ'),
  ('gk|nk', 'γκ'),
  ('n(?=[χx])', 'γ'),
  ('tz|j', 'τζ'),
  ('(?<=[ae])u', 'υ'),
  ('ou|u', 'ου'),
  ('y(?=[aeiou])i?', 'γι'),
  (r'([eio])\1', r'\1'),
]
_ONE_BY_ONE = str.maketrans('acdefgiklmnopqrstvwyz', 'ακδεφγικλμνοπκρστβωυζ')
# The Greek letters that more than one could be, and how much of a name around them to look at.
_UNSURE = 'οιβφx'
_AROUND = [(5, 3), (4, 2), (3, 2), (2, 3), (2, 2), (3, 1), (1, 2), (2, 1), (1, 1), (0, 1), (0, 0)]
_VOWELS = re.compile('ου|αι|ει|οι|[αε]υ|[αεηιουωϊϋ]')
_ACCENTED = str.maketrans('αεηιουωϊϋ', 'άέήίόύώΐΰ')
_HAS_ACCENT = re.compile('[άέήίόύώΐΰ]')


###############################################################################
# What we know
###############################################################################
def _plain(text):
  """Small letters without the accent. The dots of Νικολαΐδης stay."""
  text = unicodedata.normalize('NFD', text.lower()).replace('\u0301', '')
  return unicodedata.normalize('NFC', text).replace('ς', 'σ')


def _bare(text):
  """Without the dots either: how we look up what somebody typed in Greek."""
  return _plain(text).replace('ϊ', 'ι').replace('ϋ', 'υ')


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
  """What to look up. A b may be a β, as in Basilis, and the y of Stayros is the one of αυ."""
  ways = [word.lower(), _by_looks(word)]
  ways += [re.sub('(?<=[ae])y', 'v', way.replace('b', 'v')) for way in ways]
  return list(dict.fromkeys(ways))


@functools.cache
def _known():
  """(first names, surnames): by how they sound, all those that sound like that."""
  lasts = list(greek_names.SURNAMES)
  # Those of the women too, when theirs only loses the ς.
  lasts += [name[:-1] for name in lasts if re.search('[ηήαά]ς$', name)]
  found = {}, {}
  for known, names in zip(found, ((*greek_names.MEN, *greek_names.WOMEN), lasts), strict=True):
    for name in names:
      known.setdefault(_sound(name), []).append(name)
  return found


@functools.cache
def _accented():
  """{'νικοσ': 'Νίκος'}, for whoever writes it in Greek and without the accent."""
  firsts, lasts = _known()
  names = [name for known in (firsts, lasts) for same in known.values() for name in same]
  return {_bare(name): name for name in reversed(names)}


def _look_up(known, word, fits=None):
  """The name that a word is, or None: the one with the very same letters, or else the first
  that sounds like it."""
  ways = _readings(word)
  found = [name for way in ways for name in known.get(_sound(way), ())]
  found = [name for name in found if not fits or fits(word, name)]
  return next((name for name in found if greek.latin(name) in ways), next(iter(found), None))


def _fits(word, name):
  """Nobody types a letter twice, an nt or a th, when it isn't there. The other way round, they
  do."""
  there = greek.latin(name)
  twice = re.finditer(r'([klmnprstv])\1|nt|th', word.lower())
  return all(pair.group() in there for pair in twice)


def _first(word):
  """A first name in Greek, or None."""
  return _look_up(_known()[0], word) or greek_names.ENGLISH.get(word.lower())


###############################################################################
# A surname that we don't know
###############################################################################
def _heard(text):
  """The same letters, as somebody who only hears them could write them: one for every ο and ω,
  one for every ι, η and υ."""
  text = re.sub('(?<=[αε])υ(?=[θκξπστφχψx ])', 'φ', text)
  text = re.sub('(?<=[αε])υ', 'β', text)
  return re.sub('(?<!ο)υ', 'ι', text).translate(str.maketrans('ωηϊϋξx', 'οιιιχχ'))


@functools.cache
def _all_names():
  """(all the names one after the other, the same as they are heard)."""
  names = (*greek_names.MEN, *greek_names.WOMEN, *greek_names.SURNAMES)
  written = ' %s ' % '  '.join(map(_plain, names))
  return written, _heard(written)


@functools.cache
def _places():
  """Of every surname its letters, and on which of its vowels the accent is, from the end."""
  found = []
  for name in greek_names.SURNAMES:
    accent = _HAS_ACCENT.search(unicodedata.normalize('NFC', name.lower()))
    if accent:
      vowels = _VOWELS.finditer(_plain(name))
      found.append((_plain(name), sum(one.end() > accent.start() for one in vowels)))
  return found


def _spell(word):
  """Latin letters in Greek, each as in most of the names that have the same ones around it."""
  for old, new in _LETTERS:
    word = re.sub(old, new, word)
  text = ' %s ' % word.translate(_ONE_BY_ONE)
  written, heard = _all_names()
  sound, out = _heard(text), ''
  for n, letter in enumerate(text):
    is_unsure = letter in _UNSURE and text[n:] != 'ο '  # no surname ends in ω
    for before, after in _AROUND if is_unsure else ():
      start = max(n - before, 0)
      part = re.escape(sound[start : n + after + 1])
      found = (written[one.start() + n - start] for one in re.finditer('(?=%s)' % part, heard))
      votes = Counter(one for one in found if letter + one != 'ιυ')  # an υ is a y for most
      if votes:
        letter = votes.most_common(1)[0][0]
        break
    out += letter
  return out.strip()


def _accent(text):
  """With an accent, where most of the surnames that end like it have theirs."""
  vowels = list(_VOWELS.finditer(text))
  if len(vowels) < 2:
    return text
  place = 2
  for size in range(6, 1, -1):
    votes = Counter(
      place for name, place in _places() if place <= len(vowels) and name.endswith(text[-size:])
    )
    if votes:
      place = votes.most_common(1)[0][0]
      break
  at = vowels[-place].end() - 1
  return text[:at] + text[at].translate(_ACCENTED) + text[at + 1 :]


def _surname(word, is_ours):
  """(a surname in Greek, whether nobody but a Greek has it), or (None, False). is_ours: so is
  the first name, and then the surname may look like less."""
  word = re.sub('^e(?=[ck]onom)', 'oi', word.lower())  # Economou is Οικονόμου
  known = _look_up(_known()[1], word, _fits)
  if word in _FOREIGN and not (known and is_ours):
    return None, False
  text = re.sub('(?<=d)es$', 'is', _by_looks(word))
  is_sure = bool(_SURE.search(text))
  if known:
    return known, is_sure or known.endswith(('ου', 'ού', 'άκη'))
  if is_sure or _MAYBE.search(text) or (is_ours and _HARDLY.search(word)):
    return _title(_accent(_spell(text))), is_sure
  return None, False


###############################################################################
# Names
###############################################################################
def _title(word):
  """Its first letter is a capital and the rest aren't, with the last s as it should be."""
  word = re.sub(r'σ\b', 'ς', word.lower())
  return word[:1].upper() + word[1:]


def _is_greek(word):
  return bool(re.search('[\u0370-\u03ff\u1f00-\u1fff]', word))


def _tidy(word):
  """A word that stays in its own alphabet, with the capitals it should have, and in Greek the
  accent. McEnroe and van keep theirs: somebody thought about them."""
  if _is_greek(word):
    if _HAS_ACCENT.search(word.lower()) or not word.isalpha():
      return _title(word)
    return _accented().get(_bare(word)) or _title(_accent(_plain(word)))
  if word.isalpha() and (word.islower() or (word.isupper() and len(word) > 2)):
    return word.lower() if word in _SMALL else word[:1].upper() + word[1:].lower()
  return word


def _convert(words, at_home):
  """The words of a name in Greek, or None when they aren't."""
  latin = [n for n, word in enumerate(words) if re.fullmatch('[A-Za-z]+', word)]
  if any(n not in latin and not _is_greek(word) for n, word in enumerate(words)):
    return None
  firsts = {n: _first(words[n]) for n in latin if len(words[n]) > 1}
  by_sound = {n for n in firsts if _look_up(_known()[0], words[n])}
  if len(words) == 1:
    return [firsts[0]] if at_home and firsts.get(0) else None

  # One of them is the first name, and it isn't always the first.
  given = next((n for n in range(len(words)) if firsts.get(n) or _is_greek(words[n])), None)
  if given is None:
    return None
  known = firsts[given] if given in by_sound else _accented().get(_bare(words[given]))
  is_ours = bool(known) and greek.latin(known) not in _ANYWHERE
  out, sure, surnames = list(words), _is_greek(words[given]), 0
  for n in latin:
    if n == given:
      out[n] = firsts[n]
    elif len(words[n]) == 1:
      out[n] = _spell(words[n].lower())[:1].upper() + '.'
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
  """What to call them: their first name, or all of it when that is only an initial. given: the
  one that Google has, as it is there. Some have their surname in its place."""
  words = [word for word in name.split() if len(word) > 1 and '.' not in word]
  if not words or not name.startswith(words[0]):
    return name
  firsts = {_bare(one) for same in _known()[0].values() for one in same}
  ours = [word for word in words if _bare(word) in firsts]
  if len(ours) == 1:
    return ours[0]
  sounds = _sound(given.split()[0]) if given.split() else None
  return next((word for word in words if _sound(word) == sounds), words[0])
