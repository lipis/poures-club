"""The guide: one big page that says how all of it works, with a drawing for each thing (Lipis,
2026-12-31: "just have one page, like a help with nice pictures"). It is where What's new was,
because by now everything is new. The page is in control/guide.py.

It has chapters, in four parts. A chapter is a title, a line or two, its drawing, and the way to
the page that it is about. Whoever isn't one of us gets it without the chapters that are only for
the crew, and with other drawings where one of those would be in the picture. The numbers of the
chapters are those of whoever reads, so nobody can count what isn't there.

The drawings are files of Excalidraw, in drawings/, in the colours of Open Color. There are two of
each: .wide for computers and .tall for phones. bin/guide_drawings.mjs makes the pictures out of
them, without the words. Those are here, because they are in the language of whoever reads: a text
in a drawing is a key of i18n.py, and the page writes it over the picture, in the same hand. So
the words are real ones, for a search, for somebody who can't see them, and for a phone where
everything is bigger. How that works is on top of the script.

The numbers in the drawings are those of the code, and tests/guide_test.py says when they aren't.

A plain module: no App Engine in it."""

import collections
import functools
import json
import os

DRAWINGS = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'drawings')
WIDE, TALL = 'wide', 'tall'
LAYOUTS = (WIDE, TALL)
COVER = 'cover'  # the one on top, which has no other layout
LINE = 1.25  # how high a line of Excalidraw is, for the size of its letters

Chapter = collections.namedtuple('Chapter', 'key title text')

# What each part is called, and its chapters in the order that they are read.
PARTS = (
  (
    'Πώς είναι φτιαγμένο',
    (
      Chapter(
        'map',
        'Όλο το club σε ένα σπίτι',
        'Είμαστε μια παρέα με πολλά club. Το τένις έχει τη μεγάλη αίθουσα, και τα υπόλοιπα ένα δωμάτιο το καθένα. Πάτα ένα και πας κατευθείαν εκεί.',
      ),
      Chapter(
        'who',
        'Από επισκέπτης μέχρι admin',
        'Όλοι ξεκινούν απ’ έξω. Ανεβαίνεις όσα σκαλιά θέλεις, και κανείς δεν σε σπρώχνει.',
      ),
      Chapter(
        'join',
        'Πώς μπαίνεις σε ένα club',
        'Θέλει δύο ναι: το δικό σου, και αυτού που το έχει. Άλλος τρόπος δεν υπάρχει.',
      ),
      Chapter(
        'fans',
        'Η κερκίδα',
        'Δεν παίζεις, αλλά θες να τα βλέπεις όλα; Τα club έχουν πόρτες, το Poures Fan Club έχει θύρες.',
      ),
      Chapter(
        'company',
        'Ποιος τρέχει τι',
        'Παριστάνουμε την εταιρεία. Κάθε κομμάτι του site είναι ένα τμήμα με μία καρέκλα, και όποιος κάθεται εκεί το τρέχει χωρίς να είναι admin.',
      ),
      Chapter(
        'privacy',
        'Ποιος βλέπει τι',
        'Κουτί μέσα σε κουτί. Όποιος είναι πιο μέσα βλέπει και όλα τα πιο έξω.',
      ),
    ),
  ),
  (
    'Το τένις',
    (
      Chapter(
        'tennis',
        'Από το γήπεδο στη βαθμολογία',
        'Το Elo είναι του σκακιού, με δύο δικούς μας κανόνες. Όσο πιο ψηλά είναι ο άλλος, τόσο περισσότερα κερδίζεις.',
      ),
      Chapter(
        'live',
        'Το κινητό δίπλα στο φιλέ',
        'Ένα κινητό κρατάει το σκορ, και όλοι οι άλλοι είναι στην κερκίδα, όπου κι αν βρίσκονται.',
      ),
      Chapter(
        'year',
        'Η χρονιά',
        'Το Elo λέει πόσο καλός είσαι τώρα. Το Race λέει τι έκανες φέτος, και κάθε Ιανουάριο ξεκινάει από την αρχή.',
      ),
      Chapter(
        'slam',
        'Ένα Slam, ως το κύπελλο',
        'Τα κανονικά μας τουρνουά. Κανείς δεν σου λέει πότε θα παίξεις, αρκεί κάποτε να παίξεις.',
      ),
      Chapter(
        'bets',
        'Stoixismash',
        'Έχεις γνώμη για το ποιος θα κερδίσει; Εδώ τη στηρίζεις.',
      ),
    ),
  ),
  (
    'Τα άλλα club',
    (
      Chapter(
        'chess',
        'Σκάκι',
        'Παίζουμε στο chess.com και μετράμε εδώ. Στην κορυφή έχει χώρο για έναν.',
      ),
      Chapter(
        'road',
        'Στον δρόμο και στο βουνό',
        'Εσύ βγαίνεις έξω, το ρολόι κάνει τα υπόλοιπα.',
      ),
      Chapter(
        'poker',
        'Πόκερ',
        'Κάτω από το σπίτι έχει ένα υπόγειο. Ό,τι γίνεται εκεί κάτω μένει εκεί κάτω.',
      ),
      Chapter(
        'rooms',
        'Τα μικρά δωμάτια',
        'Το καθένα έχει τον δικό του τρόπο να μπεις, και τον δικό του λόγο να μείνεις.',
      ),
    ),
  ),
  (
    'Και όλα τα γύρω γύρω',
    (
      Chapter(
        'teams',
        'Οι άνθρωποι πίσω σου',
        'Κανείς δεν κερδίζει μόνος του. Πάρε έναν προπονητή, και κάποιον για να του ρίχνεις το φταίξιμο.',
      ),
      Chapter('academy', 'Poures Academy', 'Εκεί που οι πουρέδες φυτρώνουν.'),
      Chapter(
        'tv',
        'Poures TV',
        'Παίζει όλη μέρα, για όλους. Δεν χρειάζεται να κάνεις τίποτα, κι αυτό είναι το ωραίο.',
      ),
      Chapter(
        'pocket',
        'Στην τσέπη σου',
        'Η σελίδα σου και όλο το site, σε ένα κινητό που δεν γκρινιάζει.',
      ),
      Chapter(
        'support',
        'Αν κάτι δεν βγάζει νόημα',
        'Κανένας οδηγός δεν τα λέει όλα. Σήκωσε το ακουστικό.',
      ),
    ),
  ),
)

# Only for the crew: whoever isn't one of us doesn't hear that there is such a chapter.
CREW = frozenset(('company', 'poker', 'academy'))


###############################################################################
# What is in a drawing
###############################################################################
# Everything in per cent of the picture, so that it grows and shrinks with it.
# at: how much of the picture is there when somebody writes this, from 0 to 1.
Words = collections.namedtuple('Words', 'left top width height align valign turn at rows')
Row = collections.namedtuple('Row', 'said size color gap link')
Place = collections.namedtuple('Place', 'key left top width height')
Art = collections.namedtuple('Art', 'name width height words spots ways')


def path_of(name):
  return os.path.join(DRAWINGS, name + '.excalidraw')


def _share(value, whole):
  return round(100 * value / whole, 2)


def _is_drawn(line):
  """Whether an element is one of the picture: neither words, nor a place that only the page knows."""
  return '"type":"text"' not in line and '"customData"' not in line


@functools.cache
def art(name):
  """What the page needs of a drawing. An element is a line of its file, and most of them only
  matter to the picture, so they aren't read."""
  with open(path_of(name), encoding='utf-8') as file:
    lines = [line.rstrip(',\n') for line in file if line.startswith('{"id"')]
  paper = json.loads(lines[0])
  width, height = paper['width'], paper['height']
  shapes = sum(map(_is_drawn, lines))
  words, spots, ways, drawn, stacks = [], {}, [], 0, {}
  for line in lines:
    is_text = '"type":"text"' in line
    drawn += _is_drawn(line)
    if '"customData"' not in line:
      continue
    one = json.loads(line)
    data = one['customData']
    if not is_text:
      place = Place(
        data.get('spot') or data.get('go'),
        _share(one['x'], width),
        _share(one['y'], height),
        _share(one['width'], width),
        _share(one['height'], height),
      )
      if 'spot' in data:
        spots[place.key] = place
      else:
        ways.append(place)
      continue
    row = Row(
      one['originalText'],
      _share(one['fontSize'], width),
      one['strokeColor'],
      _share(data.get('gap', 0), width),
      one.get('link'),
    )
    if data.get('stack') in stacks:
      stacks[data['stack']].append(row)
      continue
    left, top, wide, high = data['box']
    rows = [row]
    if 'stack' in data:
      stacks[data['stack']] = rows
    words.append(
      Words(
        _share(one['x'] + left, width),
        _share(one['y'] + top, height),
        _share(wide, width),
        _share(high, height),
        one['textAlign'],
        data.get('valign', 'top'),
        one.get('angle', 0),
        round(drawn / shapes, 3),
        rows,
      )
    )
  return Art(name, width, height, words, spots, ways)


###############################################################################
# Its words, for Excalidraw itself
###############################################################################
@functools.lru_cache(maxsize=1)
def letters():
  """How wide each letter is, in thousandths of its size."""
  with open(os.path.join(DRAWINGS, 'letters.json'), encoding='utf-8') as file:
    return json.load(file)


def wide(text, size):
  known = letters()
  return sum(known.get(letter, 700) for letter in text) * size / 1000


def lines(text, size, most):
  """The text in lines that aren't wider than that, as a browser breaks it."""
  out = ['']
  for word in text.split(' '):
    longer = out[-1] + ' ' + word if out[-1] else word
    if out[-1] and wide(longer, size) > most:
      out.append(word)
    else:
      out[-1] = longer
  return out


def written(name, say, address):
  """The file of a drawing with its words in another language, for Excalidraw: it takes the lines
  as they come, so what goes where is worked out here. address: of the guide, for the links."""
  with open(path_of(name), encoding='utf-8') as file:
    drawing = json.load(file)
  blocks = collections.OrderedDict()
  for one in drawing['elements']:
    if one.get('link'):
      one['link'] = address + one['link']
    if one['type'] == 'text':
      blocks.setdefault(one['customData'].get('stack', one['id']), []).append(one)
  for block in blocks.values():
    _, down, most, high = block[0]['customData']['box']
    top, tall = block[0]['y'] + down, 0
    for one in block:
      one['originalText'] = say(one['originalText'])
      said = lines(one['originalText'], one['fontSize'], most)
      one['text'] = '\n'.join(said)
      one['height'] = len(said) * one['fontSize'] * LINE
      tall += one['height'] + one['customData'].get('gap', 0)
    tall -= block[0]['customData'].get('gap', 0)
    valign = block[0]['customData'].get('valign')
    top += {'middle': (high - tall) / 2, 'bottom': high - tall}.get(valign, 0)
    for i, one in enumerate(block):
      top += one['customData'].get('gap', 0) if i else 0
      one['y'] = round(top, 1)
      top += one['height']
  drawing['appState'] = {'viewBackgroundColor': '#ffffff'}
  drawing['files'] = {}
  return drawing
