"""The house rules of a poker place, picked with taps by whoever lives there
(Lipis, 2026-12-27): five at most, as many as the cards of a hand, so that each
rule is on a card. They belong to the place and not to one of its nights. What
the place has for the game, chips and a deck, comes on top of the five: whoever
is invited reads what to bring.

A rule is saved as 'topic-option', and main/static/img/house/ has a drawing with
that name. One of each topic, as two answers to the same question would fight.
To take a rule away, delete it here: a place that had it simply loses it.

Plain module: no App Engine imports. poker_house.py saves them; tests in
tests/house_rules_test.py.
"""

from collections import namedtuple

MOST = 5

# (key, name, ((option, its words), ...)), in the order of the form: what every
# place has an answer for first, then what to do in case of.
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
    'food',
    'Φαγητό',
    (
      ('order', 'Απ’ έξω'),
      ('bring', 'Φέρε κάτι'),
      ('before', 'Τρώμε από πριν'),
      ('felt', 'Ποτέ πάνω στην τσόχα'),
    ),
  ),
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
    'Φασαρία',
    (
      ('quiet', 'Μετά τις 12 σιγά'),
      ('kids', 'Κοιμούνται παιδιά'),
      ('loud', 'Δεν ακούει κανείς'),
    ),
  ),
  ('until', 'Ως πότε', (('one', 'Ως τη 1'), ('three', 'Ως τις 3'), ('dawn', 'Ως το πρωί'))),
  (
    'guests',
    'Παρέα',
    (('yes', 'Φέρε όποιον θες'), ('ask', 'Ρώτα πρώτα'), ('no', 'Μόνο όσοι παίζουν')),
  ),
  ('pets', 'Ζώα', (('dog', 'Έχει σκύλο'), ('cat', 'Έχει γάτα'), ('feed', 'Μην τα ταΐζεις'))),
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
# (key, the question to its owner, what the guests read when it has it, and when not)
SUPPLIES = (
  ('chips', 'Έχεις μάρκες;', 'Έχει μάρκες', 'Φέρε μάρκες'),
  ('deck', 'Έχεις τράπουλα;', 'Έχει τράπουλα', 'Φέρε τράπουλα'),
)

Rule = namedtuple('Rule', 'key topic text')
RULES = {
  '%s-%s' % (topic, option): Rule('%s-%s' % (topic, option), name, text)
  for topic, name, options in TOPICS
  for option, text in options
}


def clean(keys):
  """The rules there are out of these, the first of each topic, five at most:
  in the order they were tapped, which is the order of the cards."""
  first = {}
  for key in keys or []:
    if key in RULES:
      first.setdefault(RULES[key].topic, key)
  return list(first.values())[:MOST]


def rules(house):
  return [RULES[key] for key in clean((house or {}).get('rules'))]


def supplies(house):
  """[(key, whether the place has it, the words)], nothing about what its owner
  hasn't said."""
  return [
    (key, house[key], yes if house[key] else no)
    for key, _question, yes, no in SUPPLIES
    if (house or {}).get(key) is not None
  ]
