"""The house rules of a poker place, picked with taps by whoever lives there, or runs
the club (Lipis, 2026-12-27). As many as they like: "have them open for everyone" (Lipis,
2026-12-30). The five that matter most are on the cards of its hand, and the rest around the
table, on a smaller deck with only the drawings, where its pets are too. They belong to the
place and not to one of its nights.

On top of them, what the house covers: a proper deck, chips and a poker mat
(Lipis, 2026-12-28: "deck chips mat"), and which kind each of them is (Lipis, 2026-12-30:
"some of them are old, or new, KEM, not KEM"). What it has is there on every night at that
place. What it hasn't is brought by whoever of the table taps first, or whoever the host
picks, on the page of the night, and nobody hears a word about it. The aim is that everybody
has their own, so there is a quiet way to the shops too, and nothing more: "Don't push it".

A rule is saved as 'topic-option', and main/static/img/house/ has a drawing with
that name, and one for each of the three things. To take a rule away, delete it here: a
place that had it simply loses it.

Plain module: no App Engine imports. poker_house.py saves them; tests in
tests/house_rules_test.py.
"""

from collections import namedtuple

MOST = 5  # as many as the cards of a hand

# (key, name, ((option, its words), ...)), in the order of the form, which is how much they
# matter: first what everybody asks before they come, then what to do in case of.
TOPICS = (
  (
    'smoke',
    'Κάπνισμα',
    (
      ('in', 'Μέσα στο σπίτι'),
      ('out', 'Στο μπαλκόνι'),
      ('ask', 'Ρώτα πρώτα'),
      ('no', 'Καθόλου'),
    ),
  ),
  ('shoes', 'Παπούτσια', (('off', 'Στην πόρτα'), ('on', 'Τα κρατάς'))),
  (
    'drinks',
    'Ποτά',
    (
      ('house', 'Κερνάει το σπίτι'),
      ('bring', 'Φέρε τα δικά σου'),
      ('coaster', 'Πάντα σε σουβέρ'),
    ),
  ),
  (
    'noise',
    'Κοινή ησυχία',
    (
      ('ten', 'Μετά τις 10'),
      ('eleven', 'Μετά τις 11'),
      ('quiet', 'Μετά τις 12'),
      ('one', 'Μετά τη 1'),
      ('loud', 'Δεν ακούει κανείς'),
    ),
  ),
  ('until', 'Ως πότε', (('one', 'Ως τη 1'), ('three', 'Ως τις 3'), ('dawn', 'Ως το πρωί'))),
  (
    'guests',
    'Παρέα',
    (('yes', 'Φέρε όποιον θες'), ('ask', 'Ρώτα πρώτα'), ('no', 'Μόνο όσοι παίζουν')),
  ),
  (
    'pets',
    'Ζώα',
    (
      ('dog', 'Έχει σκύλο'),
      ('cat', 'Έχει γάτα'),
      ('guinea', 'Έχει ινδικό χοιρίδιο'),
      ('feed', 'Μην τα ταΐζεις'),
    ),
  ),
  (
    'late',
    'Άργησες;',
    (
      ('wait', 'Περιμένουμε 10′'),
      ('start', 'Ξεκινάμε χωρίς εσένα'),
      ('round', 'Κερνάς έναν γύρο'),
    ),
  ),
  ('broke', 'Έσπασες κάτι;', (('pay', 'Το πληρώνεις'), ('luck', 'Γούρι!'))),
  ('drunk', 'Ήπιες;', (('sofa', 'Έχει καναπέ'), ('taxi', 'Φεύγεις με ταξί'))),
  (
    'tidy',
    'Μάζεμα',
    (('all', 'Όλοι μαζί'), ('out', 'Όποιος βγει πρώτος'), ('leave', 'Άσ’ τα όπως είναι')),
  ),
)
# The answers that go with any other of their topic. Of the rest there is one in each, as two
# of them would fight.
ALONG = (
  'drinks-coaster',
  'pets-dog',
  'pets-cat',
  'pets-guinea',
  'pets-feed',
  'late-round',
  'drunk-sofa',
  'drunk-taxi',
)
# The topic that is never on a card: they are alive, and around the table.
PETS = 'pets'
# (key, name) of what a night needs, in the order they always show.
SUPPLIES = (('deck', 'Τράπουλα'), ('chips', 'Μάρκες'), ('mat', 'Τσόχα'))
# Which kinds there are of each, the good one first: KEM is the deck that the club plays with.
KINDS = {
  'deck': (('kem', 'KEM'), ('other', 'άλλη')),
  'chips': (('new', 'καινούριες'), ('old', 'παλιές')),
  'mat': (('new', 'καινούρια'), ('old', 'παλιά')),
}
NONE = 'none'  # what a form says of one that isn't there
# Before the key of one that somebody brings although the place has it: theirs is better.
BETTER = 'better-'


class Rule(namedtuple('Rule', 'key topic text')):
  @property
  def subject(self):
    """The key of its topic."""
    return self.key.split('-')[0]


class Supply(namedtuple('Supply', 'key name has kind')):
  """One of the three. has: None until its owner says. kind: one of its KINDS, '' until
  they say that too."""

  @property
  def words(self):
    return dict(KINDS[self.key]).get(self.kind, '')

  @property
  def good(self):
    """Whether nobody has a better kind."""
    return self.kind == KINDS[self.key][0][0]


RULES = {
  '%s-%s' % (topic, option): Rule('%s-%s' % (topic, option), name, text)
  for topic, name, options in TOPICS
  for option, text in options
}
# The rules that say from what time it has to be quiet.
QUIET = ('noise-ten', 'noise-eleven', 'noise-quiet', 'noise-one')


def clean(keys):
  """The rules there are out of these, in the order of the form: the first one of each topic,
  and all those that go along."""
  first, kept = {}, set()
  for key in keys or []:
    if key in ALONG:
      kept.add(key)
    elif key in RULES:
      first.setdefault(RULES[key].subject, key)
  return [key for key in RULES if key in kept or key in first.values()]


def rules(house):
  return [RULES[key] for key in clean((house or {}).get('rules'))]


def laid(rules):
  """How the rules of a place lie on its table: (those on the cards, those around it). The
  first five topics that it has an answer for get a card each. On the form site/house.ts does
  the same with every tap."""
  cards = {}
  for rule in rules:
    if rule.subject != PETS:
      cards.setdefault(rule.subject, rule)
  cards = list(cards.values())[:MOST]
  return cards, [rule for rule in rules if rule not in cards]


def supplies(house):
  """The three things, whether the place has each and which kind it is."""
  saved = [(key, name, (house or {}).get(key)) for key, name in SUPPLIES]
  return [
    Supply(key, name, None if it is None else bool(it), it if it in dict(KINDS[key]) else '')
    for key, name, it in saved
  ]


def covered(data):
  """What the taps of a form say of the three, as a place keeps it: the kind of each, False
  for one that isn't there, and True where nobody tapped: they are all there until somebody
  says otherwise."""
  taps = {key: data.get(key) for key, _name in SUPPLIES}
  return {
    key: tap != NONE and (tap if tap in dict(KINDS[key]) else True) for key, tap in taps.items()
  }
