"""The headline over a match on its story picture (match_story.py), the way a sports paper
would have it: from how the match went, and a little cheeky.

found() looks at the match and at everything the two of them had played until then, and says
what is worth a headline, the rarest first. Nothing that came later counts, so an old match
keeps its headline. pick() takes one of the LINES for it, always the same one for a match,
and the page puts the names in.

The names go in as they are, without an article and for whoever it is. A member who was
deleted has none any more, so a line that needs it stays out: the last kind there is, plain,
always has one without names."""

import itertools
import zlib

UPSET = 100  # Elo
STREAK = 5  # wins in a row, against anybody
AGAIN = 4  # against the same one
LOST = 3  # that had to be lost before it's worth telling
AWAY = 365  # days
NAME = 24  # letters: a longer name is cut, or the headline is small

LINES = {
  # The final of a Slam.
  'title': (
    'Το κύπελλο έχει όνομα: {winner}',
    '{winner} στην κορυφή, το κύπελλο στο ράφι',
  ),
  # The first win over them ever, in the n-th match.
  'first_win': (
    'Επιτέλους! {winner} σπάει την κατάρα',
    'Χρειάστηκαν {n} αγώνες. Άξιζε',
  ),
  # After n defeats in a row by them.
  'revenge': (
    '{winner} παίρνει το αίμα πίσω',
    'Η ρεβάνς σερβίρεται κρύα',
    '{n} ήττες, μία απάντηση',
  ),
  'upset': (
    'Ο Δαβίδ νίκησε, ο Γολιάθ ζητά ρεβάνς',
    'Το Elo δεν παίζει τένις. {winner} παίζει',
    'Κανείς δεν το περίμενε. Ούτε {winner}',
    'Τα προγνωστικά έλεγαν άλλα',
  ),
  # The end of n wins in a row of the other.
  'stopper': (
    '{n} νίκες σερί, και μετά {winner}',
    'Το σερί τελείωσε. {winner} έσβησε τα φώτα',
  ),
  # n wins in a row, with this one.
  'streak': (
    '{winner} δεν σταματάει: {n} στη σειρά',
    '{n} νίκες σερί. Ποιος έχει σειρά;',
    'Το σερί έγινε {n}. Υπάρχει πυροσβεστήρας;',
  ),
  # n in a row against the same one.
  'again': (
    'Το ίδιο έργο, {n}η προβολή',
    '{loser}, αυτό το έχουμε ξαναδεί',
    'Déjà vu. Ξανά',
  ),
  # The first set was lost: only a match that was played live has its sets.
  'comeback': (
    '{winner} ξύπνησε στο δεύτερο σετ',
    'Πίσω στην αρχή, μπροστά στο τέλος',
  ),
  # After more than a year.
  'reunion': (
    'Χρόνια και ζαμάνια, και {winner} θυμάται ακόμα',
    'Σαν να μην πέρασε μια μέρα',
  ),
  'first': (
    'Χάρηκα για τη γνωριμία',
    'Πρώτο ραντεβού, χωρίς λουλούδια',
  ),
  # One set and no more.
  'short': (
    'Ένα σετ, και σπίτια μας',
    'Σύντομο, αλλά μετράει',
    '{winner} δεν είχε χρόνο για δεύτερο',
  ),
  # The other took no set.
  'sweep': (
    'Γρήγορα, καθαρά και λίγο άκαρδα',
    '{loser} ψάχνει ακόμα την μπάλα',
    '{winner} είχε δουλειές μετά',
    'Κανένα σετ, πολλές δικαιολογίες',
  ),
  # The last of n sets decided it.
  'tight': (
    'Χρειάστηκαν {n} σετ και δύο μπανάνες',
    'Παραλίγο, {loser}. Παραλίγο',
    'Κρίθηκε στα νεύρα. Και λίγο στα γόνατα',
    'Ένα σετ διαφορά, μια ζωή κουβέντα',
  ),
  'draw': (
    'Κανείς δεν κέρδισε, όλοι έχουν δίκιο',
    'Ισοπαλία. Το Elo ανασήκωσε τους ώμους',
    'Φίλοι και μετά τον αγώνα',
  ),
  'plain': (
    '{winner} κερδίζει. {loser} κερνάει',
    'Ρεβάνς ζητά {loser}, διακοπές {winner}',
    '{loser} κατηγορεί τον αέρα',
    'Η ρακέτα είπε την τελευταία λέξη',
  ),
}


def _winner(match_db):
  if match_db.player1_sets == match_db.player2_sets:
    return None
  won = match_db.player1_sets > match_db.player2_sets
  return match_db.player1_key if won else match_db.player2_key


def _run(match_dbs, player_key):
  """How many of these they won in a row, up to the last one."""
  won = itertools.takewhile(lambda match_db: _winner(match_db) == player_key, match_dbs)
  return len(list(won))


def found(match_db, theirs1, theirs2, title=False, sets=()):
  """[(kind, n)] of a match, the rarest first.

  theirs1, theirs2: what each of the two had played before it, the last one first. title: it
  won them a Slam. sets: the games of each set, those of the winner first, if known."""
  winner, loser = match_db.player1_key, match_db.player2_key
  sets1, sets2 = match_db.player1_sets, match_db.player2_sets
  if sets1 == sets2:
    return [('draw', 0)]
  meetings = [db for db in theirs1 if loser in (db.player1_key, db.player2_key)]
  streak, stopped = _run(theirs1, winner) + 1, _run(theirs2, loser)
  again, lost = _run(meetings, winner) + 1, _run(meetings, loser)
  never = all(_winner(db) != winner for db in meetings)
  below = match_db.elo2 - match_db.elo1 if match_db.elo1 and match_db.elo2 else 0
  kinds = (
    ('title', title, 0),
    ('first_win', never and len(meetings) >= LOST, len(meetings) + 1),
    ('revenge', lost >= LOST, lost),
    ('upset', below >= UPSET, 0),
    ('stopper', stopped >= STREAK, stopped),
    ('streak', streak >= STREAK, streak),
    ('again', again >= AGAIN, again),
    ('comeback', sets and sets[0][0] < sets[0][1], 0),
    ('reunion', meetings and (match_db.date - meetings[0].date).days > AWAY, 0),
    ('first', not meetings, 0),
    ('short', sets1 + sets2 == 1, 0),
    ('sweep', not sets2, 0),
    ('tight', sets1 - sets2 == 1, sets1 + sets2),
    ('plain', True, 0),
  )
  return [(kind, n) for kind, there, n in kinds if there]


def pick(match_id, kinds, winner, loser):
  """(the line, its n) of the first of these kinds that has one for the two of them. winner,
  loser: their names, None for somebody who isn't here any more."""
  gone = [blank for blank, name in (('{winner}', winner), ('{loser}', loser)) if not name]
  for kind, n in kinds:
    lines = [line for line in LINES[kind] if not any(blank in line for blank in gone)]
    if lines:
      # Not id % len(lines): the ids that the datastore gives out are nearly all even.
      return lines[zlib.crc32(str(match_id).encode()) % len(lines)], n
  raise LookupError(kinds)


def short(name):
  return name if len(name) <= NAME else name[: NAME - 1].rstrip() + '…'
