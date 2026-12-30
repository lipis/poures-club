"""THE DAILY PEEL, the paper on the bar of the Poker club: every big night is on its front
page once it is over, the way it happened (Lipis, 2026-12-30).

1. A night is big when it is a tournament, or when it has a name of its own
   (poker_store.SPECIALS). Any other night is nobody's business.
2. Nobody writes these. A story comes out of what was tapped at the table (moments()): who
   came down the stairs and when, who was late, who left, and who was the last one there. The
   words are LINES, and a night has the same ones every time.
3. There is no money in it, and nobody in it is one of us: they are their characters
   (poker_persona.py), and a guest is an unknown face.
4. It is for the club, until the owner of the place lets it out by the back door
   (PokerNight.leaked, control/poker_news.py). Whatever gets out says neither the day nor who
   asked for more chips (outside()).

The texts are Greek and go through i18n where they are shown. {who}: the names, without an
article, for whoever it is. Plain module: no App Engine imports. Tests in
tests/poker_news_test.py."""

from collections import Counter
from collections import namedtuple
from datetime import timedelta
import zlib

import poker
import poker_stats
import poker_tour

NAME = 'The Daily Peel'
# Two that do the same within this long did it together.
TOGETHER = timedelta(minutes=15)
# For a surprise: as many at the table at least, and everybody else had a better Elo.
CROWD = 4

# Something that happened: when (UTC), what (a key of LINES), the ids of the players who did it,
# and where they finished, for whoever went out of a tournament.
Moment = namedtuple('Moment', 'at kind who place')
# What the paper knows. kind: a key of HEADS. who: whoever was there, in the order they sat
# down. star: whoever the headline is about. standing: as in poker_tour.standings(), and
# nothing for a cash night. duel: seconds that the last two needed.
Story = namedtuple('Story', 'kind who star moments seconds late standing duel seed')

# {what happened: ((for one, for more of them), ...)}. It is the turn of the next one whenever
# the same thing happens again.
LINES = {
  'open': (
    (
      '{who} κατεβαίνει πρώτα τα σκαλιά. Η πόρτα κλείνει.',
      '{who} κατεβαίνουν τα σκαλιά. Η πόρτα κλείνει πίσω τους.',
    ),
  ),
  'in': (
    ('{who} χτυπάει δύο φορές και μπαίνει.', '{who} χτυπάνε δύο φορές και μπαίνουν.'),
    (
      'Έρχεται και {who}. Κάποιος βρίσκει μια καρέκλα.',
      'Έρχονται και {who}. Κάποιος βρίσκει καρέκλες.',
    ),
    (
      '{who}: «Είχε κίνηση στη γέφυρα.» Δεν το πιστεύει κανείς.',
      '{who}: «Είχε κίνηση στη γέφυρα.» Δεν το πιστεύει κανείς.',
    ),
  ),
  'more': (
    ('{who} ζητάει κι άλλες μάρκες.', '{who} ζητάνε κι άλλες μάρκες.'),
    ('{who} ξαναβάζει το χέρι στην τσέπη.', '{who} ξαναβάζουν το χέρι στην τσέπη.'),
    (
      'Λίγες μάρκες ακόμα για {who}. Φταίνε τα χαρτιά.',
      'Λίγες μάρκες ακόμα για {who}. Φταίνε τα χαρτιά.',
    ),
  ),
  'gone': (('{who} μένει χωρίς μάρκες.', '{who} μένουν χωρίς μάρκες.'),),
  'back': (
    (
      '{who} ξανακάθεται. Ήταν η πιο σύντομη καληνύχτα της βραδιάς.',
      '{who} ξανακάθονται. Ήταν η πιο σύντομη καληνύχτα της βραδιάς.',
    ),
  ),
  'out': (
    (
      '{who} λέει καληνύχτα και ανεβαίνει τα σκαλιά.',
      '{who} λένε καληνύχτα και ανεβαίνουν τα σκαλιά.',
    ),
    ('{who} σηκώνεται. Η καρέκλα μένει ζεστή.', '{who} σηκώνονται. Οι καρέκλες μένουν ζεστές.'),
    ('{who} φεύγει όσο είναι ακόμα καιρός.', '{who} φεύγουν όσο είναι ακόμα καιρός.'),
  ),
  'end': (
    (
      'Το φως το σβήνει {who}. Εδώ δεν ήταν ποτέ κανείς.',
      '{who} σηκώνονται μαζί. Σβήνουν τα φώτα. Εδώ δεν ήταν ποτέ κανείς.',
    ),
  ),
  # It closed by itself (poker.settle()).
  'lost': (('Από εδώ και πέρα δεν κρατούσε κανείς σημειώσεις.',) * 2,),
  'bust': (
    ('Τέλος για {who}. Η μπάρα είναι από πάνω.',) * 2,
    (
      '{who} σπρώχνει τα πάντα στη μέση. Δεν γυρίζει τίποτα.',
      '{who} σπρώχνουν τα πάντα στη μέση. Δεν γυρίζει τίποτα.',
    ),
    (
      '{who} περίμενε ένα χαρτί. Το χαρτί δεν ήρθε.',
      '{who} περίμεναν ένα χαρτί. Το χαρτί δεν ήρθε.',
    ),
    (
      'Το river είχε άλλη γνώμη. {who} πάει για μπίρα.',
      'Το river είχε άλλη γνώμη. {who} πάνε για μπίρα.',
    ),
  ),
  'duel': (('Έμειναν {who}. Στο δωμάτιο δεν μιλάει κανείς.',) * 2,),
  'deal': (('{who} κοιτάζονται, δίνουν τα χέρια και το αφήνουν εδώ.',) * 2,),
  'win': (('{who} έχει όλες τις μάρκες. Οι άλλοι έχουν από μια ιστορία.',) * 2,),
}

# {what the night was like: the headlines}. {star}: the last name of whoever won it.
HEADS = {
  'reunion': ('Το reunion, όπως έγινε',),
  'lost': ('Κανείς δεν θυμάται πώς τελείωσε',),
  'deal': ('Κέρδισαν όλοι. Δεν το παραδέχεται κανείς.',),
  # Whoever won it had won the one before as well.
  'again': ('{star}. Πάλι.',),
  'surprise': ('{star} από το πουθενά', '{star}; Κανείς δεν το περίμενε.'),
  'plain': (
    '{star} τα παίρνει όλα',
    'Όλες οι μάρκες, μία στοίβα: {star}',
    '{star}, και μετά όλοι οι άλλοι',
  ),
}
# Under the headline. n: how many they were. hours: '5:12'. time: when it was over.
LEADS = {
  'reunion': 'Μετά από τόσα χρόνια, {n} από την παλιοπαρέα κατέβηκαν τα ίδια σκαλιά. Ξανανέβηκαν μετά από {hours} ώρες. Ποιος κέρδισε, δεν το λέει κανείς.',
  'lost': 'Κάθισαν {n}. Στις {time} κάποιος ζήτησε στιλό, και μετά δεν έγραψε τίποτα κανείς.',
  'deal': 'Κάθισαν {n}. Στις {time} όσοι είχαν μείνει έδωσαν τα χέρια, πριν προλάβουν να το μετανιώσουν.',
}
LEAD = (
  'Κάθισαν {n}. Στις {time} κάποιος είχε όλες τις μάρκες, και οι άλλοι εξηγούσαν γιατί δεν φταίνε.'
)
# What the owner of the place (poker_club.OWNER) has to say about it, a different one each time.
QUOTES = (
  'Εδώ δεν παίζει κανείς πόκερ. Μαγειρεύουμε.',
  'Ήταν γενέθλια. Ποιου; Κάποιου.',
  'Το φως ήταν ανοιχτό γιατί οι πατάτες φοβούνται το σκοτάδι.',
  'Δεν άκουσα τίποτα. Ήμουν εδώ όλη νύχτα.',
  'Chips; Φυσικά και έχουμε. Με αλάτι ή με ξίδι;',
)

# The first edition is about the pub itself, and it is for all of us.
PUB_HEAD = 'Η παμπ άλλαξε χέρια. Οι πατάτες μένουν.'
PUB_LEAD = 'Το {pub} στην Avenue P έχει καινούριο ιδιοκτήτη. Κανείς στην μπάρα δεν έχει γνωρίσει ποτέ κάποιον O’Poure, και τώρα δεν ξέρει κανείς ούτε τι κάνει ο καινούριος στο υπόγειο.'
PUB_TEXT = (
  'Τον λένε {owner} και φέρνει πατάτες από μακριά. Έσφιξε το χέρι όλων δύο φορές και κέρασε μία μπίρα. Τη δεύτερη την πλήρωσαν.',
  'Στις τρεις το πρωί οι γείτονες άκουσαν κάποιον να φωνάζει «river». Το ποτάμι είναι σε άλλη γειτονιά.',
  'Στην πόρτα του υπογείου στέκεται κάποιος με δερμάτινο. «Αποθήκη», λέει. Για πατάτες; «Για πατάτες.»',
)


def is_big(night_db):
  """Whether the paper writes about it. night_db: one of poker_store.played()."""
  return bool((night_db.tournament or night_db.special) and poker.live(night_db.actions))


###############################################################################
# What happened
###############################################################################
def _cash(night_db):
  """[Moment] with one player each."""
  found, left, seen = [], set(), set()
  for action in poker.live(night_db.actions):
    who = action['player']
    if action['kind'] == poker.OUT:
      kind = 'lost' if action.get('auto') else 'out'
      left.add(who)
    else:
      kind = 'back' if who in left else 'more' if who in seen else 'in'
      left.discard(who)
      seen.add(who)
    found.append(Moment(poker.parse_time(action['at']), kind, [who], None))
  return found


def _tournament(night_db):
  actions, out = poker.live(night_db.actions), poker_tour.replay(night_db.actions)[2]
  standing = poker_tour.standings(night_db.actions, night_db.deal)
  places = {who: place for place, ids in standing for who in ids if who in out}
  final = {a['player']: a['n'] for a in actions if a['kind'] == poker_tour.BUST}
  found, playing, seen = [], set(), set()
  for action in actions:
    who, kind, place = action['player'], action['kind'], None
    if kind == poker_tour.ADDON:
      continue
    if kind == poker_tour.BUST:
      playing.discard(who)
      # With a rebuy after it, it was no goodbye.
      place = places.get(who) if final[who] == action['n'] else None
      kind = 'bust' if place else 'gone'
    else:
      kind = 'more' if who in playing else 'back' if who in seen else 'in'
      playing.add(who)
      seen.add(who)
    found.append(Moment(poker.parse_time(action['at']), kind, [who], place))
  top = [who for place, ids in standing if place in (1, None) for who in ids]
  if not poker_tour.finished(night_db.actions, night_db.deal):
    return found
  if poker_stats.undecided(night_db):
    end = Moment(poker_stats.ended_at(night_db), 'lost', [], None)
  else:
    end = Moment(poker_stats.ended_at(night_db), 'deal' if len(top) > 1 else 'win', top, None)
  last = max((n for n, one in enumerate(found) if one.kind != 'bust'), default=-1)
  busts = found[last + 1 :]
  # The last two, from the moment that the third one stood up.
  if end.kind == 'win' and len(busts) > 1:
    two = Moment(busts[-2].at, 'duel', top + busts[-1].who, None)
    found.insert(len(found) - 1, two)
  return found + [end]


def _together(found, began=None):
  """The same with whoever did the same thing at the same time in one Moment, and names for how
  the night began and how it ended. began: when the clock of a tournament did."""
  first, last = began or found[0].at, found[-1].at
  opened = [one for one in found if one.kind == 'in' and one.at - first <= TOGETHER]
  rest = [one for one in found if one not in opened]
  made = [Moment(first, 'open', [who for one in opened for who in one.who], None)]
  tail = len(rest)
  while tail and rest[tail - 1].kind in ('out', 'lost') and last - rest[tail - 1].at <= TOGETHER:
    tail -= 1
  for one in rest[:tail]:
    # Whoever goes out of a tournament has a place, so does it alone.
    same = made[-1].kind == one.kind and one.place is None and one.at - made[-1].at <= TOGETHER
    if same and one.kind not in ('gone', 'duel') and not set(one.who) & set(made[-1].who):
      made[-1] = made[-1]._replace(who=made[-1].who + one.who)
    else:
      made.append(one)
  end = rest[tail:]
  if any(one.kind == 'lost' for one in end):
    made.append(Moment(last, 'lost', [], None))
  elif end:
    made.append(Moment(last, 'end', [who for one in end for who in one.who], None))
  return made


def moments(night_db):
  """[Moment], the first one first."""
  if not night_db.tournament:
    return _together(_cash(night_db))
  began = (night_db.clock or {}).get('began')
  return _together(_tournament(night_db), began and poker.parse_time(began))


###############################################################################
# The story
###############################################################################
def _members(night_db):
  """A guest has an id for one night only."""
  return {player['id'] for player in night_db.players if player['user']}


def _kind(night_db, star, before, elo):
  if night_db.special:
    return 'reunion'
  if poker_stats.undecided(night_db) or not star:
    return 'lost'
  if len(star) > 1:
    return 'deal'
  if star[0] in before and star[0] in _members(night_db):
    return 'again'
  field = [elo.get(who, poker_tour.START) for who in elo if who != star[0]]
  if len(field) + 1 >= CROWD and elo.get(star[0], poker_tour.START) < min(field):
    return 'surprise'
  return 'plain'


def tell(night_db, before=(), elo=None):
  """The Story of a big night. before: whoever won the tournament before it (ids of players).
  elo: {player id: what they had when they sat down}, for whoever sat down."""
  what = moments(night_db)
  star = poker_stats.winners(night_db)
  duel = 0
  if night_db.tournament and star and len(star) == 1:
    duel = poker_stats.story(night_db)['heads_up']
  who = list(dict.fromkeys(one for moment in what for one in moment.who))
  late = {one for moment in what if moment.kind == 'in' for one in moment.who}
  standing = poker_tour.standings(night_db.actions, night_db.deal) if star else []
  return Story(
    kind=_kind(night_db, star, before, elo or {}),
    who=who,
    star=star,
    moments=what,
    seconds=poker_stats.seconds(night_db),
    late=len(late),
    standing=[(place, ids) for place, ids in standing if place],
    duel=duel,
    seed=zlib.crc32(str(night_db.key.id()).encode()),
  )


def outside(story):
  """The same for whoever isn't in the club: what isn't there can't get out."""
  hidden = ('more', 'gone', 'back') if story.standing else ('more',)
  return story._replace(moments=[one for one in story.moments if one.kind not in hidden])


def head(story):
  texts = HEADS[story.kind]
  return texts[story.seed % len(texts)]


def lead(story):
  return LEADS.get(story.kind, LEAD)


def lines(story):
  """[(Moment, (its words for one, for more of them))]."""
  told, found = Counter(), []
  for moment in story.moments:
    texts = LINES[moment.kind]
    found.append((moment, texts[(story.seed + told[moment.kind]) % len(texts)]))
    told[moment.kind] += 1
  return found
