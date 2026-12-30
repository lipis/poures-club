"""The tennis profile of a player (Lipis, 2026-12-28: "like the ATP does"): what there is
about their tennis, and nothing else.

1. What they say themselves (PICKS), each with one tap that is saved at once
   (control/tennis.py), and nobody types anything. Their tennis nationality is any flag in
   the world, whoever they are and wherever they live: "We are all Greeks, but what's your
   tennis nationality?" Until they pick one they play for the club, which has a flag of its
   own (flags.OURS). Then the hand, the backhand, the shot they are proud of, and where
   they prepare for the Finals (CAMPS, camps.py).
2. What their matches say: this year and all the years next to each other, on every
   surface and in the situations that count (win_loss), and against everybody they have
   played (rivals).
3. What a coach makes of it: a few lines in the notebook that only the box of the player
   sees (notes). Everything in it is counted from the matches, and the advice is dry.
4. The same in one or two words (kinds), and who should play next (overdue), for whoever has
   the tennis of the Academy (control/academy.py).

All of it is pure. played is what control.player.played_matches() gives, the newest
first."""

import collections

import flags

# says: how it reads on their page, where nobody sees the question.
Pick = collections.namedtuple('Pick', 'key icon name says')
HANDS = [
  Pick('left', 'arrow-left', 'Αριστερό', 'Αριστερόχειρας'),
  Pick('right', 'arrow-right', 'Δεξί', 'Δεξιόχειρας'),
]
BACKHANDS = [
  Pick('one', '1-square', 'Με το ένα', 'Μπακχάντ με το ένα'),
  Pick('two', '2-square', 'Με τα δύο', 'Μπακχάντ με τα δύο'),
]
SHOTS = [
  Pick('serve', 'rocket-takeoff', 'Σερβίς', 'Σερβίς'),
  Pick('forehand', 'lightning-charge', 'Φορχάντ', 'Φορχάντ'),
  Pick('backhand', 'arrow-return-left', 'Μπακχάντ', 'Μπακχάντ'),
  Pick('volley', 'fast-forward', 'Βολέ', 'Βολέ'),
  Pick('slice', 'scissors', 'Σλάις', 'Σλάις'),
  Pick('drop', 'feather', 'Ντροπ σοτ', 'Ντροπ σοτ'),
  Pick('lob', 'cloud-arrow-up', 'Λόμπα', 'Λόμπα'),
  Pick('legs', 'person-walking', 'Τα πόδια', 'Τα πόδια'),
  Pick('net', 'dice-5', 'Το φιλέ', 'Το φιλέ'),
  Pick('moan', 'megaphone', 'Η γκρίνια', 'Η γκρίνια'),
]
# Where somebody prepares (Lipis, 2026-12-30: "somebody is traveling around in the
# mountains, somebody is in the city, somebody in the academy ... somebody is like, he's
# retired"). A kind of place and never an address. says: what goes on there. Each has its
# picture, static/img/camps/<key>.svg.
CAMPS = [
  Pick('mountain', 'snow2', 'Στα βουνά', 'Μαζεύει οξυγόνο για το τρίτο σετ.'),
  Pick('city', 'buildings', 'Στην πόλη', 'Ψάχνει ελεύθερο γήπεδο. Και πάρκινγκ.'),
  Pick('academy', 'mortarboard', 'Στην ακαδημία', 'Εκατό σερβίς πριν από το πρωινό.'),
  Pick('village', 'house-heart', 'Στο χωριό', 'Τη διατροφή την έχει αναλάβει η γιαγιά.'),
  Pick('couch', 'tv', 'Στον καναπέ', 'Βλέπει Poures TV και το λέει ανάλυση.'),
  Pick('retired', 'umbrella', 'Στη σύνταξη', 'Λέει ότι σταμάτησε. Το λέει κάθε χρόνο.'),
]
# The field of model.User that each of them is, without its tennis_.
PICKS = {'hand': HANDS, 'backhand': BACKHANDS, 'shot': SHOTS, 'camp': CAMPS}

# On top of the list, for whoever doesn't look for one: the club and where the good ones
# come from.
FIRST = 'poures gr es ch rs it us au ar fr gb-eng hr de se cz pl jp br cy dk no at bg ca'.split()

CLAY, HARD, GRASS = 'clay', 'hard', 'grass'
SURFACES = (CLAY, HARD, GRASS)

FORM = 10  # the matches that say how somebody is these days
FEW = 5  # fewer than this say nothing
MET = 3  # and so do fewer than this between two players
EDGE = 0.05  # so much better or worse than their Elo, and it is no accident
APART = 10  # points between two surfaces, and one of them is better
REST = 14  # days without a match
PRIOR = 6  # sets: what the Elo says counts as much as so many between the two


def clean(name, value):
  """What they tapped, or '' for what isn't there."""
  if name == 'flag':
    return value if value == flags.OURS else flags.clean(value)
  return value if any(pick.key == value for pick in PICKS[name]) else ''


def pick_of(name, value):
  return next((pick for pick in PICKS[name] if pick.key == value), None)


###############################################################################
# The numbers
###############################################################################
class Tally(collections.namedtuple('Tally', 'won drawn lost')):
  __slots__ = ()

  @property
  def played(self):
    return sum(self)

  @property
  def share(self):
    """How many of a hundred they win."""
    return 100 * self.won / self.played if self.played else 0


def tally(rows):
  results = collections.Counter(one.result for one in rows)
  return Tally(results['win'], results['draw'], results['loss'])


def is_decided_late(one):
  """It went to the last set."""
  return one.won + one.lost >= 3 and abs(one.won - one.lost) == 1


def after_a_loss(played):
  """The matches right after a loss."""
  return [one for one, before in zip(played, played[1:]) if before.result == 'loss']


# On both sides a Tally. key: a surface, or one of the situations.
Line = collections.namedtuple('Line', 'key now ever')


def win_loss(played, year, lefties=()):
  """This year next to all of them, as on the ATP's own page: everything first, then the
  surfaces, the one they play the most first, and then the situations. A line without a
  match isn't there. lefties: the keys of whoever plays with the left."""
  most = collections.Counter(one.surface for one in played)
  surfaces = sorted(SURFACES, key=lambda surface: -most[surface])
  kinds = [('all', lambda one: True)]
  kinds += [(surface, lambda one, on=surface: one.surface == on) for surface in surfaces]
  kinds += [
    ('late', is_decided_late),
    ('underdog', lambda one: one.gap > 0),
    ('lefty', lambda one: one.opponent_key in lefties),
  ]
  lines = []
  for key, is_in in kinds:
    rows = [one for one in played if is_in(one)]
    if rows:
      now = [one for one in rows if one.date and one.date.year == year]
      lines.append(Line(key, tally(now), tally(rows)))
  return lines


def best_surface(played):
  """The one they win the most on, None before there is enough to compare."""
  lines = {
    surface: tally([one for one in played if one.surface == surface]) for surface in SURFACES
  }
  enough = [surface for surface in SURFACES if lines[surface].played >= MET]
  return max(enough, key=lambda surface: lines[surface].share) if enough else None


Rival = collections.namedtuple('Rival', 'key tally sets elo last')


def rivals(played):
  """Whoever they have played, the ones they meet the most first. sets: (won, lost)."""
  theirs = collections.defaultdict(list)
  for one in played:
    theirs[one.opponent_key].append(one)
  found = [
    Rival(
      key,
      tally(rows),
      (sum(one.won for one in rows), sum(one.lost for one in rows)),
      sum(one.elo_diff for one in rows),
      rows[0].date,
    )
    for key, rows in theirs.items()
  ]
  return sorted(found, key=lambda rival: -rival.tally.played)


###############################################################################
# The notebook
###############################################################################
# rival: the key of whoever it is about, for the {name} in the text. None for no name.
Note = collections.namedtuple('Note', 'icon text advice values rival')


def edges(met, chances):
  """[(how much better than their Elo they do, their Rival)], the best first. chances: {the
  key of somebody on the ranking: the chance of a set against them, by the Elo of the two
  today}. A few sets between two players say little, so the Elo has a say in it too."""
  found = []
  for rival in met:
    if rival.key in chances and rival.tally.played >= MET:
      won, lost = rival.sets
      chance = chances[rival.key]
      found.append(((won + PRIOR * chance) / (won + lost + PRIOR) - chance, rival))
  return sorted(found, key=lambda pair: -pair[0])


def _about(icon, text, advice, rival):
  score = {'won': rival.tally.won, 'lost': rival.tally.lost}
  return Note(icon, text, advice, score, rival.key)


def _against(met, chances):
  found = edges(met, chances)
  if found and found[0][0] >= EDGE:
    text = '{name}: {won}–{lost}, καλύτερα απ’ όσο λέει το Elo.'
    yield _about('graph-up-arrow', text, 'Εδώ είναι οι βαθμοί. Κλείσε γήπεδο.', found[0][1])
  if found and found[-1][0] <= -EDGE:
    text = '{name}: {won}–{lost}, χειρότερα απ’ όσο λέει το Elo.'
    yield _about('exclamation-triangle', text, 'Εδώ θέλει σχέδιο.', found[-1][1])


def _form(played):
  last = tally(played[:FORM])
  if last.played < FEW:
    return
  advice = 'Μισά μισά. Θέλει δουλειά.'
  if last.share >= 70:
    advice = 'Μην αλλάξεις τίποτα. Ούτε κάλτσες.'
  elif last.share <= 30:
    advice = 'Πάμε πάλι από το σερβίς.'
  values = {'won': last.won, 'n': last.played}
  yield Note('activity', 'Νίκες στους τελευταίους {n}: {won}.', advice, values, None)


def _surface(played):
  counts = [(one, tally([row for row in played if row.surface == one])) for one in SURFACES]
  told = sorted((pair for pair in counts if pair[1].played >= FEW), key=lambda p: -p[1].share)
  if len(told) < 2 or told[0][1].share - told[-1][1].share < APART:
    return
  (best, up), (worst, down) = told[0], told[-1]
  values = {'best': best, 'up': round(up.share), 'worst': worst, 'down': round(down.share)}
  yield Note('layers', '{best} {up}%, {worst} {down}%.', 'Το γήπεδο το κλείνεις εσύ.', values, None)


def _late(played):
  last = tally([one for one in played if is_decided_late(one)])
  if last.played < FEW:
    return
  good = last.won >= last.lost
  advice = 'Αντέχει. Άσ’ το να τραβήξει.' if good else 'Λιγότερες μπίρες, περισσότερο τρέξιμο.'
  values = {'won': last.won, 'lost': last.lost}
  yield Note('hourglass-bottom', 'Στο τελευταίο σετ: {won}–{lost}.', advice, values, None)


def _bounce(played):
  after = tally(after_a_loss(played))
  if after.played < FEW:
    return
  good = after.share >= 50
  advice = 'Μια ήττα κάνει θαύματα.' if good else 'Μετά από ήττα παγωτό, όχι ρεβάνς.'
  values = {'won': after.won, 'lost': after.lost}
  yield Note('arrow-repeat', 'Μετά από ήττα: {won}–{lost}.', advice, values, None)


def _rest(played, today):
  days = (today - played[0].date).days if played and played[0].date else 0
  if days >= REST:
    yield Note('telephone', '{n} μέρες χωρίς αγώνα.', 'Πάρε τηλέφωνο.', {'n': days}, None)


def notes(played, today, chances):
  """The lines of the notebook: what there is to do first, then what to know. In the {best}
  and the {worst} there is the key of a surface. chances: as in edges()."""
  return [
    *_rest(played, today),
    *_against(rivals(played), chances),
    *_form(played),
    *_surface(played),
    *_late(played),
    *_bounce(played),
  ]


###############################################################################
# In one or two words
###############################################################################
Kind = collections.namedtuple('Kind', 'key icon name')
KINDS = {
  kind.key: kind
  for kind in (
    # How it goes these days.
    Kind('new', 'flower1', 'Τώρα ξεκινάει'),
    Kind('hot', 'fire', 'Σε φόρμα'),
    # And what they are good at.
    Kind('giants', 'lightning-charge', 'Ρίχνει γίγαντες'),
    Kind('steel', 'hourglass-bottom', 'Νεύρα από ατσάλι'),
    Kind(CLAY, 'layers', 'Θέλει χώμα'),
    Kind(HARD, 'layers', 'Θέλει σκληρό'),
    Kind(GRASS, 'layers', 'Θέλει γρασίδι'),
    Kind('all', 'grid', 'Παντός γηπέδου'),
  )
}


def _these_days(played):
  if len(played) < FEW:
    return 'new'
  return 'hot' if tally(played[:FORM]).share >= 70 else None


def _good_at(played):
  uphill = tally([one for one in played if one.gap > 0])
  if uphill.played >= FEW and uphill.share >= 45:
    return 'giants'
  late = tally([one for one in played if is_decided_late(one)])
  if late.played >= FEW and late.share >= 60:
    return 'steel'
  lines = [(one, tally([row for row in played if row.surface == one])) for one in SURFACES]
  told = sorted((pair for pair in lines if pair[1].played >= FEW), key=lambda p: -p[1].share)
  if len(told) > 1 and told[0][1].share - told[1][1].share >= APART:
    return told[0][0]
  return 'all'


def kinds(played):
  """One or two of KINDS: how it goes these days, if there is something to say, and what they
  are good at, once there are enough matches to tell."""
  now = _these_days(played)
  found = [now] if now == 'new' else [now, _good_at(played)]
  return [KINDS[key] for key in found if key]


APART_FOR = 30  # days since two have met
Overdue = collections.namedtuple('Overdue', 'one two gap days')


def overdue(ranked, played_by, today):
  """The two who should play next: those with the closest Elo who haven't met for a month.
  ranked: whoever has a place on the ranking, so all of them have been on court lately. gap:
  their points apart. days: since the last time, None for never. played_by: {the key of a
  player: their matches}."""
  found = []
  for place, one in enumerate(ranked):
    met = {}
    for match in played_by[one.key]:  # the newest first
      if match.date:
        met.setdefault(match.opponent_key, (today - match.date).days)
    for two in ranked[place + 1 :]:
      days = met.get(two.key)
      if days is None or days >= APART_FOR:
        gap = abs(round(one.elo - two.elo))
        found.append((gap, -(days or 10**6), len(found), Overdue(one, two, gap, days)))
  return min(found)[-1] if found else None
