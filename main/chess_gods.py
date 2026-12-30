"""Which god of chess each of us is (Lipis, 2026-12-30: "we are the chess gods", "figure it
out which school they are from"). Nobody picks one: it comes out of all the games between us
(chess_style.py), so it can change when they do, every Monday.

1. The first of us in the Elo of the club is Magnus, for as long as that lasts.
2. Everybody else gets one of the OTHERS, no two of us the same, in the way that fits all of
   us best together (cast()). More of us than gods, and the next ones start over.
3. What a god looks for (`traits`) is what their chess is known for, as Traits of
   chess_style.py and how much each one counts, and the openings that they are known for, with
   the white pieces and with the black ones (`books`).
4. The page says why: the three things that somebody has the most of the god's, each one a
   number with the average of all of us next to it, and the one that they miss the most.
5. Under FEW games it says nothing yet, and up to SURE ones that it can still change.

A god is somebody who was the champion of the world. What the page says about their life is
known and stays true, and nothing here is about anything but their chess.

All of it is pure."""

import collections
import functools
import itertools
import math

import chess_openings
import chess_style
from chess_style import FEW
from legends import Photo

SURE = 30  # games
BOOKS = 'books'  # the trait of the god's own openings

# short: what we call them. years: as the champion of the world, (since, None) for the one who
# still is. school: how they play. fact: one more thing.
God = collections.namedtuple('God', 'key name short years school fact traits books photo')

MAGNUS = God(
  key='magnus',
  name='Magnus Carlsen',
  short='Magnus',
  years=(2013, 2023),
  school='Παίρνει μια ίση θέση και τη σφίγγει, κίνηση την κίνηση, ώσπου να σπάσει ο άλλος.',
  fact='No. 1 στον κόσμο από το 2011.',
  traits={'precise': 1, 'clean': 1, 'closes': 1, 'endings': 1, 'black': 0.75, 'returns': 0.5},
  books=((), ()),
  photo=Photo(
    'magnus.jpg',
    'Ο Magnus Carlsen πάνω από τη σκακιέρα.',
    'Magnus Carlsen in 2023 (52638329349).jpg',
    'Frans Peeters',
    'CC BY-SA 2.0',
  ),
)

OTHERS = (
  God(
    key='kasparov',
    name='Garry Kasparov',
    short='Kasparov',
    years=(1985, 2000),
    school='Επίθεση από την πρώτη κίνηση. Αν πρέπει να δώσει κομμάτια για το ματ, τα δίνει.',
    fact='No. 1 στον κόσμο για 255 μήνες.',
    traits={'attack': 1, 'checks': 1, 'gems': 1, 'closes': 0.5, 'opening': 0.5, BOOKS: 0.5},
    books=(('Scotch', 'Queens-Gambit'), ('Sicilian', 'Kings-Indian-Defense', 'Grunfeld')),
    photo=Photo(
      'kasparov.jpg',
      'Ο Garry Kasparov μιλάει μπροστά σε ένα μικρόφωνο.',
      'Garri kasparow 20070318.jpg',
      'Elke Wetzig (Elya)',
      'CC BY-SA 3.0',
    ),
  ),
  God(
    key='karpov',
    name='Anatoly Karpov',
    short='Karpov',
    years=(1975, 1985),
    school='Δεν βιάζεται. Παίρνει ένα ένα τα τετράγωνα, ώσπου ο άλλος να μην έχει πού να πάει.',
    fact='Πάνω από 160 τουρνουά με το όνομά του στην κορυφή.',
    traits={'mated': 1, 'long': 1, BOOKS: 1, 'castles': 0.5, 'endings': 0.5, 'clean': 0.5},
    books=(('Queens-Gambit', 'Ruy-Lopez'), ('Caro-Kann', 'Petrovs', 'Queens-Indian', 'Nimzo')),
    photo=Photo(
      'karpov.jpg',
      'Ο Anatoly Karpov, από κοντά.',
      'Anatoly Karpov 2017 april.jpg',
      'Veni Markovski',
      'CC BY-SA 4.0',
    ),
  ),
  God(
    key='fischer',
    name='Bobby Fischer',
    short='Fischer',
    years=(1972, 1975),
    school='Παίζει μόνο για τη νίκη, με λευκά και με μαύρα. Οι ισοπαλίες είναι για τους άλλους.',
    fact='Είκοσι νίκες στη σειρά στον δρόμο για τον τίτλο.',
    traits={'fights': 1, 'castles': 1, BOOKS: 1, 'mates': 0.5, 'checks': 0.5, 'black': 0.5},
    books=(
      ('Kings-Indian-Attack', 'Ruy-Lopez'),
      ('Sicilian', 'Kings-Indian-Defense', 'Grunfeld'),
    ),
    photo=Photo(
      'fischer.jpg',
      'Ο Bobby Fischer σκύβει πάνω από τη σκακιέρα, στη Λειψία το 1960.',
      'Bobby Fischer 1960 in Leipzig in color.jpg',
      'Ulrich Kohls',
      'CC BY-SA 3.0',
    ),
  ),
  God(
    key='kramnik',
    name='Vladimir Kramnik',
    short='Kramnik',
    years=(2000, 2007),
    school='Αλλάζει νωρίς τις βασίλισσες, χτίζει τείχος, και άντε να το ρίξεις.',
    fact='Πήρε τον τίτλο από τον Kasparov χωρίς να χάσει ούτε μία παρτίδα.',
    traits={'queens': 1, 'draws': 1, 'endings': 0.75, 'returns': 0.75, BOOKS: 0.75},
    books=(('Reti', 'Catalan', 'Queens-Gambit'), ('Ruy-Lopez', 'Petrovs', 'Slav', 'Semi-Slav')),
    photo=Photo(
      'kramnik.jpg',
      'Ο Vladimir Kramnik πάνω από τη σκακιέρα.',
      'Kramnik Vladimir (29490544661).jpg',
      'Andreas Kontokanis',
      'CC BY-SA 2.0',
    ),
  ),
  God(
    key='anand',
    name='Viswanathan Anand',
    short='Anand',
    years=(2007, 2013),
    school='Βλέπει την κίνηση αμέσως, και έχει τελειώσει πριν καταλάβεις ότι άρχισε.',
    fact='Ο πρώτος grandmaster της Ινδίας, και πέντε φορές πρωταθλητής κόσμου.',
    traits={'quick': 1.5, BOOKS: 1, 'fast': 0.75, 'black': 0.5, 'opening': 0.5},
    books=(('Ruy-Lopez',), ('Scandinavian', 'Semi-Slav', 'Sicilian')),
    photo=Photo(
      'anand.jpg',
      'Ο Viswanathan Anand πάνω από τη σκακιέρα.',
      'Viswanathan Anand (2016) (cropped).jpeg',
      'Wolfgang Jekel',
      'CC BY 2.0',
    ),
  ),
  God(
    key='gukesh',
    name='Gukesh Dommaraju',
    short='Gukesh',
    years=(2024, 2026),
    school='Όσο πιο δύσκολη η θέση, τόσο πιο βαθιά μετράει. Κρατάει ζωντανή κάθε παρτίδα.',
    fact='Στα 18 του, ο πιο νέος αδιαμφισβήτητος πρωταθλητής κόσμου που υπήρξε.',
    traits={'returns': 1, 'slow': 0.75, 'clean': 0.5, 'long': 0.5, 'mated': 0.5},
    books=((), ()),
    photo=Photo(
      'gukesh.jpg',
      'Ο Gukesh Dommaraju πάνω από τη σκακιέρα.',
      'Gukesh in 2025.jpg',
      'Frans Peeters',
      'CC BY-SA 2.0',
    ),
  ),
  God(
    key='sindarov',
    name='Javokhir Sindarov',
    short='Sindarov',
    years=(2026, None),
    school='Όλα μπροστά και όποιος προλάβει. Πίεση χωρίς σταματημό.',
    fact='Θυσίασε τη βασίλισσα στα γενέθλιά του, και δύο μέρες μετά ήταν πρωταθλητής κόσμου, στα 21.',
    traits={'storm': 1, 'mates': 1, 'king': 1, 'gems': 0.5, 'attack': 0.5, 'checks': 0.5},
    books=((), ()),
    photo=Photo(
      'sindarov.jpg',
      'Ο Javokhir Sindarov κοιτάζει τον φακό.',
      'Javokhir Sindarov at the Naroditsky Memorial Rapid and Blitz 2026.jpg',
      'ChessKelly',
      'CC BY 4.0',
    ),
  ),
)

ALL = {god.key: god for god in (MAGNUS, *OTHERS)}

# Why somebody is who they are, one line of it. key: of the Trait. value, everybody: how much
# of it they have, and all of us on average. games: how many they've played. opening:
# chess_openings.find(), for the openings of the god.
Why = collections.namedtuple('Why', 'key value everybody games opening')
# What the page says of somebody: the God, None while it's early. why: three of them. misses:
# the one more that they'd need, or None. more: how many games until it says something. sure:
# whether they have played enough for it to stay.
School = collections.namedtuple('School', 'god why misses more sure')


def known(god, seat):
  """Whether a game of theirs started with an opening that the god is known for."""
  return seat.opening.startswith(god.books[0 if seat.white else 1])


def counted(what):
  """The games of an opening, or of more than one, as a Trait to count next to the others."""
  return chess_style.Trait(BOOKS, 1, 'times', '', chess_style.games(what))


def library(god):
  return counted(lambda seat: known(god, seat))


def shelf(opening):
  """opening: chess_openings.find()."""
  return counted(lambda seat: chess_openings.find(seat.opening) == opening)


def points(book):
  """{username: {key of the god: how much they play like them}}, and what it comes out of:
  {key of the god: {username: {key of the Trait: chess_style.scores()}}}."""
  plain = chess_style.scores(book, chess_style.TRAITS.values())
  parts, found = {}, {name: {} for name in plain}
  for god in ALL.values():
    own = chess_style.scores(book, [library(god)]) if any(god.books) else {}
    parts[god.key] = {name: {**plain[name], **own.get(name, {})} for name in plain}
    size = math.sqrt(sum(weight**2 for weight in god.traits.values()))
    for name in plain:
      mine = parts[god.key][name]
      found[name][god.key] = (
        sum(weight * mine.get(key, 0) for key, weight in god.traits.items()) / size
      )
  return found, parts


def cast(names, likes):
  """{username: key of their god}. names: whoever has played enough, the highest Elo first.
  likes: points()."""
  found = {name: MAGNUS.key for name in names[:1]}
  keys, rest = [god.key for god in OTHERS], names[1:]
  while rest:
    group, rest = rest[: len(keys)], rest[len(keys) :]
    best = max(
      itertools.permutations(keys, len(group)),
      key=lambda picks: sum(likes[name][key] for name, key in zip(group, picks)),
    )
    found.update(zip(group, best))
  return found


def is_so(trait, value, everybody):
  """Whether the number itself says so too, by more than its rounding."""
  if value is None or everybody is None:
    return False
  return trait.sign * (value - everybody) > (0.01 if trait.unit == 'share' else 0.05 * everybody)


def reasons(god, seats, everybody, mine):
  """(the three things that they have the most of the god's, the one that they miss the most
  or None). everybody: the Seats of all of us. mine: their part of points()."""
  found = []
  for key, weight in god.traits.items():
    if key not in mine:
      continue
    trait, opening = chess_style.TRAITS.get(key), None
    if key == BOOKS:
      played = collections.Counter(
        chess_openings.find(seat.opening) for seat in seats if known(god, seat)
      )
      if not played:
        continue
      opening = played.most_common(1)[0][0]
      trait = shelf(opening)
    value, all_of_us = chess_style.ratio(trait, seats), chess_style.ratio(trait, everybody)
    if value is None:
      continue
    found.append((weight * mine[key], trait, Why(key, value, all_of_us, len(seats), opening)))
  found.sort(key=lambda one: -one[0])
  why = [one for like, trait, one in found if like > 0 and is_so(trait, one.value, one.everybody)]
  misses = [
    one
    for like, trait, one in reversed(found)
    if like < 0
    and trait.key != BOOKS
    and is_so(trait._replace(sign=-trait.sign), one.value, one.everybody)
  ]
  return why[:3], misses[0] if misses else None


@functools.lru_cache(maxsize=4)
def of(order):
  """{username: School} for everybody of the club (chess_style.book()). order: their usernames,
  the highest Elo first, as a tuple."""
  return schools(chess_style.book(frozenset(order)), order)


def schools(book, order):
  likes, parts = points(book)
  gods = cast([name for name in order if name in likes], likes)
  everybody = [seat for some in book.values() for seat in some]
  found = {}
  for name, seats in book.items():
    if name not in gods:
      found[name] = School(None, [], None, max(1, FEW - len(seats)), False)
      continue
    god = ALL[gods[name]]
    why, misses = reasons(god, seats, everybody, parts[god.key][name])
    found[name] = School(god, why, misses, 0, len(seats) >= SURE)
  return found
