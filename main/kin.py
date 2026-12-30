"""What everyone in the family is to everyone else (family.py), worked out from
what they are to its keeper: the keeper's mother sees the keeper's sister as a
daughter.

Only what is certain. A grandmother can be from either side, and a child can
have another parent than the keeper's wife. There it says nothing (None), and
the page falls back on what they are to the keeper. For a few it matters through
whom they are family, and that the keeper can say (ASKS): which sister's son he
is, and with two sisters, whose husband.

The husband of a sister and the wife of a brother are in it too, and from the
husband's side his parents and nobody else. The children of a couple are of both.

Plain module: no App Engine imports. Tests in tests/kin_test.py. Everybody here
has an `id`, a `relation` (KEEPER for the keeper) and the ids of their `parent`
and `spouse`, or None.
"""

from collections import namedtuple
import re

# kind: the same for her and for him. row: the generation, the oldest on top.
Relation = namedtuple('Relation', 'key name kind sex row')
RELATIONS = (
  Relation('mother', 'Μαμά', 'parent', 'f', -1),
  Relation('father', 'Μπαμπάς', 'parent', 'm', -1),
  Relation('sister', 'Αδερφή', 'sibling', 'f', 0),
  Relation('brother', 'Αδερφός', 'sibling', 'm', 0),
  Relation('sister-husband', 'Άντρας αδερφής', 'sibling-spouse', 'm', 0),
  Relation('brother-wife', 'Γυναίκα αδερφού', 'sibling-spouse', 'f', 0),
  Relation('sister-mother-in-law', 'Πεθερά αδερφής', 'sibling-parent-in-law', 'f', -1),
  Relation('sister-father-in-law', 'Πεθερός αδερφής', 'sibling-parent-in-law', 'm', -1),
  Relation('daughter', 'Κόρη', 'child', 'f', 1),
  Relation('son', 'Γιος', 'child', 'm', 1),
  Relation('niece', 'Ανιψιά', 'nibling', 'f', 1),
  Relation('nephew', 'Ανιψιός', 'nibling', 'm', 1),
  Relation('wife', 'Γυναίκα', 'spouse', 'f', 0),
  Relation('husband', 'Άντρας', 'spouse', 'm', 0),
  Relation('partner-f', 'Η σύντροφος', 'partner', 'f', 0),
  Relation('partner-m', 'Ο σύντροφος', 'partner', 'm', 0),
  Relation('grandmother', 'Γιαγιά', 'grandparent', 'f', -2),
  Relation('grandfather', 'Παππούς', 'grandparent', 'm', -2),
  Relation('aunt', 'Θεία', 'aunt', 'f', -1),
  Relation('uncle', 'Θείος', 'aunt', 'm', -1),
  Relation('cousin-f', 'Ξαδέρφη', 'cousin', 'f', 0),
  Relation('cousin-m', 'Ξάδερφος', 'cousin', 'm', 0),
  Relation('mother-in-law', 'Πεθερά', 'parent-in-law', 'f', -1),
  Relation('father-in-law', 'Πεθερός', 'parent-in-law', 'm', -1),
  Relation('sister-in-law', 'Κουνιάδα', 'sibling-in-law', 'f', 0),
  Relation('brother-in-law', 'Κουνιάδος', 'sibling-in-law', 'm', 0),
)
BY_KEY = {relation.key: relation for relation in RELATIONS}
KEEPER = Relation('', '', 'keeper', 'm', 0)
KEEPER_F = Relation('keeper-f', '', 'keeper', 'f', 0)  # when it is a woman
UNKNOWN = Relation('', '', '', '', 0)  # of whoever waits at the door (family.waiting)

# {a kind or a relation: the relations of whoever they can be family through}.
ASKS = {
  'child': ('wife', 'husband', 'partner-f', 'partner-m'),
  'nibling': (
    'sister',
    'brother',
    'sister-husband',
    'brother-wife',
    'sister-in-law',
    'brother-in-law',
  ),
  'sister-husband': ('sister',),
  'brother-wife': ('brother',),
}

# {(kind, sex): name}: the relations above, and those only the others have.
NAMES = {(relation.kind, relation.sex): relation.name for relation in RELATIONS}
NAMES.update(
  {
    ('grandchild', 'f'): 'Εγγονή',
    ('grandchild', 'm'): 'Εγγονός',
    ('great-grandchild', 'f'): 'Δισέγγονη',
    ('great-grandchild', 'm'): 'Δισέγγονος',
    ('great-grandparent', 'f'): 'Προγιαγιά',
    ('great-grandparent', 'm'): 'Προπάππους',
    ('child-in-law', 'f'): 'Νύφη',
    ('child-in-law', 'm'): 'Γαμπρός',
    ('child-in-law-sibling', 'f'): 'Αδερφή νύφης',
    ('child-in-law-sibling', 'm'): 'Αδερφός νύφης',
    ('child-parent-in-law', 'f'): 'Συμπεθέρα',
    ('child-parent-in-law', 'm'): 'Συμπέθερος',
  }
)

# {who looks: {whom they see: what that one is to them}}, only where it is always
# so. Besides the kinds above it goes by what else is known of them (known_as).
SEES = {
  'parent': {
    'keeper': 'child',
    'sibling': 'child',
    'spouse': 'child-in-law',
    'sibling-spouse': 'child-in-law',
    'child': 'grandchild',
    'child of a sibling': 'grandchild',
    'cousin': 'nibling',
  },
  'grandparent': {
    'keeper': 'grandchild',
    'sibling': 'grandchild',
    'child': 'great-grandchild',
    'child of a sibling': 'great-grandchild',
  },
  'aunt': {'keeper': 'nibling', 'sibling': 'nibling'},
  'cousin': {'keeper': 'cousin', 'sibling': 'cousin'},
  'sibling': {
    'keeper': 'sibling',
    'sibling': 'sibling',
    'wife': 'sibling-spouse',
    'spouse of one here': 'sibling-spouse',
    'child': 'nibling',
    'child of one here': 'nibling',
  },
  'sibling-spouse': {'keeper': 'sibling-in-law', 'child': 'nibling'},
  'spouse of one here': {'sibling': 'sibling-in-law', 'child of one here': 'nibling'},
  'sibling-parent-in-law': {'keeper': 'child-in-law-sibling', 'parent': 'child-parent-in-law'},
  'his parent': {
    'the son': 'child',
    'his wife': 'child-in-law',
    'her sibling': 'child-in-law-sibling',
    'their child': 'grandchild',
  },
  'spouse': {
    'keeper': 'spouse',
    'sibling': 'sibling-in-law',
    'nibling': 'nibling',
    'parent-in-law': 'parent',
    'sibling-in-law': 'sibling',
  },
  'partner': {
    'keeper': 'partner',
    'parent-in-law': 'parent',
    'sibling-in-law': 'sibling',
    'child of an in-law': 'nibling',
  },
  'parent-in-law': {
    'keeper': 'child-in-law',
    'sibling-in-law': 'child',
    'child of the couple': 'grandchild',
    'child of an in-law': 'grandchild',
  },
  'sibling of the wife': {'keeper': 'sibling-spouse'},
  'sibling of the husband': {'keeper': 'sibling-spouse'},
  'sibling-in-law': {
    'keeper': 'sibling-in-law',
    'sibling-in-law': 'sibling',
    'child of the couple': 'nibling',
    'child of an in-law': 'nibling',
  },
  'child': {'keeper': 'parent', 'child': 'sibling', 'nibling': 'cousin'},
  'nibling': {'keeper': 'aunt'},
  'child of one here': {'child of one here': 'cousin'},
  'child of an in-law': {'child of an in-law': 'cousin'},
}
# The same from the other side. A sister's husband and a wife's brother are not
# here: in Greek the one is γαμπρός and the other κουνιάδος, so SEES has both.
BACK = {
  'parent': 'child',
  'child': 'parent',
  'grandparent': 'grandchild',
  'grandchild': 'grandparent',
  'great-grandparent': 'great-grandchild',
  'great-grandchild': 'great-grandparent',
  'parent-in-law': 'child-in-law',
  'child-in-law': 'parent-in-law',
  'aunt': 'nibling',
  'nibling': 'aunt',
  'cousin': 'cousin',
  'sibling': 'sibling',
  'child-in-law-sibling': 'sibling-parent-in-law',
  'child-parent-in-law': 'child-parent-in-law',
}


def question(relation):
  """What to ask about somebody with this relation (a key of ASKS), or None."""
  return next((one for one in (relation.kind, relation.key) if one in ASKS), None)


def can_be_through(asked, people):
  return [person for person in people if person.relation.key in ASKS[asked]]


def married_to(person, people):
  """The sibling whose husband or wife this is. When there is only one it can
  be, nobody has to say. None for everybody else, and while it isn't known."""
  if person.relation.kind != 'sibling-spouse':
    return None
  siblings = {one.id: one for one in can_be_through(person.relation.key, people)}
  if person.spouse in siblings:
    return siblings[person.spouse]
  others = [p for p in people if p.relation == person.relation and p.id != person.id]
  if any(other.spouse not in siblings for other in others):
    return None
  free = siblings.keys() - {other.spouse for other in others}
  return siblings[free.pop()] if len(free) == 1 else None


def parent_of(person, people):
  """The parent of a child, when it is known: of a couple, the sibling."""
  asked = question(person.relation)
  if person.relation.kind not in ('child', 'nibling'):
    return None
  parent = next((one for one in can_be_through(asked, people) if one.id == person.parent), None)
  return parent and (married_to(parent, people) or parent)


def parents_of(person, people):
  """The parents of a child, as far as they are known. The keeper is never one of
  them: of their own children it is only the other parent."""
  parent = parent_of(person, people)
  if not parent:
    return []
  couples = ((one, married_to(one, people)) for one in people)
  return [parent] + [one for one, other in couples if other and other.id == parent.id]


def their_son(people):
  """The ids of the son of those two from a husband's side, and of his wife.
  With more than one husband in the family nobody knows whose they are."""
  husbands = [one for one in people if one.relation.key == 'sister-husband']
  if len(husbands) != 1:
    return None, None
  wife = married_to(husbands[0], people)
  return husbands[0].id, wife and wife.id


def known_as(person, people):
  """All that SEES can go by for somebody, the most exact first."""
  relation, parent = person.relation, parent_of(person, people)
  through = parent.relation.kind if parent else None
  # A wife of him, or a husband of her: theirs call the keeper what Greek calls that.
  has = lambda spouse, sex: (
    any(one.relation.key == spouse for one in people)
    and any(one.relation.kind == 'keeper' and one.relation.sex == sex for one in people)
  )
  son, wife = their_son(people)
  known = {
    'his parent': bool(son) and relation.kind == 'sibling-parent-in-law',
    'the son': person.id == son,
    'his wife': person.id == wife,
    'her sibling': bool(wife) and relation.kind == 'sibling',
    'their child': bool(parent) and parent.id in (son, wife),
    'wife': relation.key == 'wife',
    'spouse of one here': bool(married_to(person, people)),
    'sibling of the wife': relation.kind == 'sibling-in-law' and has('wife', 'm'),
    'sibling of the husband': relation.kind == 'sibling-in-law' and has('husband', 'f'),
    'child of the couple': through in ('spouse', 'partner'),
    'child of one here': through == 'sibling',
    # Also of somebody's husband, when it isn't known whose he is.
    'child of a sibling': through in ('sibling', 'sibling-spouse'),
    'child of an in-law': through == 'sibling-in-law',
    relation.kind: True,
  }
  return [name for name, so in known.items() if so]


def kind_between(viewer, person, people):
  """What `person` is to `viewer`, as a kind, or None."""
  one, other = married_to(viewer, people), married_to(person, people)
  if (one and one.id == person.id) or (other and other.id == viewer.id):
    return 'spouse'
  # Whoever they are the parents of, a couple is both.
  above, below = parent_of(viewer, people), parent_of(person, people)
  if above and above.id in (person.id, other and other.id):
    return 'parent'
  if below and below.id in (viewer.id, one and one.id):
    return 'child'
  if above and below and above.id == below.id:
    return 'sibling'
  for a in known_as(viewer, people):
    for b in known_as(person, people):
      kind = SEES.get(a, {}).get(b) or BACK.get(SEES.get(b, {}).get(a))
      if kind:
        return kind
  return None


def uncles_of(person, people):
  """Everybody who is certainly an uncle or an aunt of theirs."""
  return [one for one in people if kind_between(person, one, people) == 'aunt']


def seen_by(viewer, person, people):
  """The name of what `person` is to `viewer`, or None when it isn't certain."""
  if viewer.id == person.id:
    return None
  if viewer.relation.kind == 'keeper':
    return person.relation.name
  return NAMES.get((kind_between(viewer, person, people), person.relation.sex))


###############################################################################
# How somebody is called
###############################################################################
ACCENTED = 'άέήίόύώΐΰ'
# One of a syllable. Two vowels that sound like one are one.
SOUND = re.compile('[αεου][ιί]|[οαε][υύ]|[αεηιουωϊϋ%s]' % ACCENTED)


def vocative(name, sex):
  """A Greek name as it is said to whoever has it: Πέτρο, Αντώνη, Αλέξανδρε,
  Παππού. Those of the women, and what isn't Greek, stay as they are."""
  if sex != 'm':
    return name
  return ' '.join(_vocative(word) for word in name.split())


def _vocative(word):
  if not word.endswith('ς'):
    return word
  if word.lower() in ('θείος', 'γιος'):
    return word[:-2] + 'ε'
  if word.endswith('ός'):
    return word[:-2] + 'έ'
  if word.endswith('ος'):
    sounds = SOUND.findall(word.lower())
    far = len(sounds) > 2 and sounds[-3][-1] in ACCENTED
    return word[:-2] + ('ε' if far or word.endswith('αντίνος') else 'ο')
  return word[:-1]
