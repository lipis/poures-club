"""The headline over a match on its story picture (match_story.py), the way a sports paper
would have it: from how the match went, and a little cheeky.

found() looks at what the match was for, a Slam or a bet, and at everything the two of them
had played until then, and says what is worth a headline, the rarest first. Nothing that came
later counts, so an old match keeps its headline. pick() takes one of the LINES for it, always
the same one for a match, and the page puts the names in.

The names go in as they are, without an article and for whoever it is. A member who was
deleted has none any more, so a line that needs it stays out: the last kind there is, plain,
always has one without names."""

import itertools
import zlib

from bet import BEST_OF

UPSET = 100  # Elo
STREAK = 5  # wins in a row, against anybody
AGAIN = 4  # against the same one
LOST = 3  # that had to be lost before it's worth telling
AWAY = 365  # days
NAME = 24  # letters: a longer name is cut, or the headline is small
# These go before whatever the two had played, a Slam's trophy before a dinner.
TOP = ('title', 'bet', 'bet_lost', 'semi_final', 'bet_point', 'bet_alive')

LINES = {
  # The final of a Slam.
  'title': (
    'Το κύπελλο έχει όνομα: {winner}',
    '{winner} στην κορυφή, το κύπελλο στο ράφι',
  ),
  # It settled a bet, for whoever won it.
  'bet': (
    '{loser} τρώει, {winner} πληρώνει',
    'Τραπέζι για δύο. Κερνάει {winner}',
    'Το στοίχημα τελείωσε. Πεινάει κανείς;',
  ),
  # It settled a bet for the other: the sets that they won were enough.
  'bet_lost': (
    '{winner} πήρε τον αγώνα, {loser} τον λογαριασμό',
    'Η πιο ακριβή ήττα της χρονιάς',
  ),
  'bet_draw': (
    'Ισοπαλία στο γήπεδο, λογαριασμός στο τραπέζι',
    'Το στοίχημα τελείωσε. Πεινάει κανείς;',
  ),
  # To the final of a Slam. The other may still get there too, by a second chance.
  'semi_final': (
    'Επόμενη στάση: Final',
    '{winner} στο Final, και όχι στην εξέδρα',
  ),
  # Whoever won it can win a bet with the next one: they have n sets to go.
  'bet_point': (
    '{winner} μυρίζει ήδη το δείπνο',
    '{winner} έχει bet point',
    'Ακόμα {n} σετ και σερβίρουμε',
  ),
  # The other could have won the bet with it.
  'bet_alive': (
    '{winner} κρατάει το στοίχημα ζωντανό',
    'Το δείπνο θα περιμένει λίγο ακόμα',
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
  # To the next round of a Slam.
  'through': (
    '{winner} προχωράει, {loser} κάνει ντους',
    'Ένα εμπόδιο λιγότερο',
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
    '{winner} κερδίζει. Και κερνάει κιόλας',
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


def at_stake(match_db, slam, bet):
  """What the match did for whatever it was for: {kind: n}. slam: its label (control/slam.py)
  and bet: as it is on the page (match_story.py), each None without one."""
  drawn, kinds = _winner(match_db) is None, {}
  if slam and not drawn and slam['won_by'] == match_db.player1_key.id():
    kinds['title' if slam['final'] else 'semi_final' if slam['semi_final'] else 'through'] = 0
  if bet and bet['winner'] is not None:
    kinds['bet_draw' if drawn else 'bet_lost' if bet['winner'] else 'bet'] = 0
  elif bet and not drawn and min(bet['left']) <= BEST_OF:
    left = bet['left'][0]
    kinds['bet_point' if left <= BEST_OF else 'bet_alive'] = left
  return kinds


def found(match_db, theirs1, theirs2, stake=None, sets=()):
  """[(kind, n)] of a match, the rarest first.

  theirs1, theirs2: what each of the two had played before it, the last one first. stake: of
  at_stake(). sets: the games of each set, those of the winner first, if known."""
  winner, loser = match_db.player1_key, match_db.player2_key
  sets1, sets2, stake = match_db.player1_sets, match_db.player2_sets, stake or {}
  if sets1 == sets2:
    return [('bet_draw', 0)] * ('bet_draw' in stake) + [('draw', 0)]
  meetings = [db for db in theirs1 if loser in (db.player1_key, db.player2_key)]
  streak, stopped = _run(theirs1, winner) + 1, _run(theirs2, loser)
  again, lost = _run(meetings, winner) + 1, _run(meetings, loser)
  never = all(_winner(db) != winner for db in meetings)
  below = match_db.elo2 - match_db.elo1 if match_db.elo1 and match_db.elo2 else 0
  kinds = (
    *((kind, kind in stake, stake.get(kind)) for kind in TOP),
    ('first_win', never and len(meetings) >= LOST, len(meetings) + 1),
    ('revenge', lost >= LOST, lost),
    ('upset', below >= UPSET, 0),
    ('stopper', stopped >= STREAK, stopped),
    ('streak', streak >= STREAK, streak),
    ('again', again >= AGAIN, again),
    ('comeback', sets and sets[0][0] < sets[0][1], 0),
    ('through', 'through' in stake, 0),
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
