"""What everyone in the family is to everyone else (family.py), worked out from
what they are to its keeper: the keeper's mother sees the keeper's sister as a
daughter.

Only what is certain. A grandmother can be from either side, and a child can
have another parent than the keeper's partner, so there it says nothing (None)
and the page falls back on what they are to the keeper. Of a child the keeper
can say who else in the family is the parent (`parent`), which settles most.
The husband of a sister and the wife of a brother are in it too, and nobody else
from their side. The children of the one are the other's as well.

Plain module: no App Engine imports. Tests in tests/kin_test.py.
"""

from collections import namedtuple

# kind: the same for her and for him. row: the generation, the oldest on top.
Relation = namedtuple('Relation', 'key name kind sex row')
RELATIONS = (
  Relation('mother', 'Μαμά', 'parent', 'f', -1),
  Relation('father', 'Μπαμπάς', 'parent', 'm', -1),
  Relation('sister', 'Αδερφή', 'sibling', 'f', 0),
  Relation('brother', 'Αδερφός', 'sibling', 'm', 0),
  Relation('sister-husband', 'Άντρας αδερφής', 'sibling-spouse', 'm', 0),
  Relation('brother-wife', 'Γυναίκα αδερφού', 'sibling-spouse', 'f', 0),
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

# Those with a parent to pick, and who that can be.
CHILDREN = ('child', 'nibling')
PARENTS = ('spouse', 'partner', 'sibling', 'sibling-spouse', 'sibling-in-law')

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
  }
)

# (who looks, whom they see): what that one is to them, where it is always so.
ALWAYS = {
  ('parent', 'keeper'): 'child',
  ('parent', 'sibling'): 'child',
  ('parent', 'child'): 'grandchild',
  ('parent', 'spouse'): 'child-in-law',
  ('parent', 'sibling-spouse'): 'child-in-law',
  ('sibling', 'keeper'): 'sibling',
  ('sibling', 'sibling-spouse'): 'sibling-spouse',
  ('sibling-spouse', 'keeper'): 'sibling-in-law',
  ('sibling-spouse', 'sibling'): 'sibling-in-law',
  ('sibling-spouse', 'parent'): 'parent-in-law',
  ('sibling-spouse', 'child'): 'nibling',
  ('sibling', 'sibling'): 'sibling',
  ('sibling', 'parent'): 'parent',
  ('sibling', 'grandparent'): 'grandparent',
  ('sibling', 'aunt'): 'aunt',
  ('sibling', 'cousin'): 'cousin',
  ('sibling', 'child'): 'nibling',
  ('child', 'keeper'): 'parent',
  ('child', 'child'): 'sibling',
  ('child', 'parent'): 'grandparent',
  ('child', 'sibling'): 'aunt',
  ('child', 'sibling-spouse'): 'aunt',
  ('child', 'grandparent'): 'great-grandparent',
  ('child', 'nibling'): 'cousin',
  ('nibling', 'keeper'): 'aunt',
  ('nibling', 'child'): 'cousin',
  ('spouse', 'keeper'): 'spouse',
  ('spouse', 'parent'): 'parent-in-law',
  ('spouse', 'sibling'): 'sibling-in-law',
  ('spouse', 'parent-in-law'): 'parent',
  ('partner', 'keeper'): 'partner',
  ('partner', 'parent-in-law'): 'parent',
  ('grandparent', 'keeper'): 'grandchild',
  ('grandparent', 'sibling'): 'grandchild',
  ('grandparent', 'child'): 'great-grandchild',
  ('aunt', 'keeper'): 'nibling',
  ('aunt', 'sibling'): 'nibling',
  ('cousin', 'keeper'): 'cousin',
  ('cousin', 'sibling'): 'cousin',
  ('parent-in-law', 'keeper'): 'child-in-law',
  ('parent-in-law', 'spouse'): 'child',
  ('parent-in-law', 'partner'): 'child',
  ('sibling-in-law', 'keeper'): 'sibling-in-law',
}
# The same when one of them is a child whose parent (its kind) is known.
# (who looks, the parent, whom they see) for a child that looks,
UP = {
  ('nibling', 'sibling', 'parent'): 'grandparent',
  ('nibling', 'sibling', 'sibling'): 'aunt',
  ('nibling', 'sibling', 'sibling-spouse'): 'aunt',
  ('nibling', 'sibling', 'grandparent'): 'great-grandparent',
  ('child', 'spouse', 'parent-in-law'): 'grandparent',
  ('child', 'partner', 'parent-in-law'): 'grandparent',
}
# and (who looks, the child, its parent) for a child that is seen.
DOWN = {
  ('parent', 'nibling', 'sibling'): 'grandchild',
  ('sibling', 'nibling', 'sibling'): 'nibling',
  ('sibling-spouse', 'nibling', 'sibling'): 'nibling',
  ('grandparent', 'nibling', 'sibling'): 'great-grandchild',
  ('parent-in-law', 'child', 'spouse'): 'grandchild',
  ('parent-in-law', 'child', 'partner'): 'grandchild',
}


def siblings_of(relation, people):
  """The siblings who can be married to somebody with this relation."""
  if relation.kind != 'sibling-spouse':
    return []
  sex = 'f' if relation.sex == 'm' else 'm'
  return [p for p in people if p.relation.kind == 'sibling' and p.relation.sex == sex]


def married_to(person, people):
  """The sibling whose husband or wife this is. With only one it can be, nobody
  has to say. None for everybody else, and while it isn't known."""
  can_be = siblings_of(person.relation, people)
  picked = next((one for one in can_be if one.id == person.spouse), None)
  return picked or (can_be[0] if len(can_be) == 1 else None)


def parent_of(person, people):
  """Of a child, the parent the keeper picked: of a couple, the sibling."""
  if person.relation.kind not in CHILDREN:
    return None
  parent = next((one for one in people if one.id == person.parent), None)
  return parent and (married_to(parent, people) or parent)


def seen_by(viewer, person, people):
  """The name of what `person` is to `viewer`, or None when it isn't certain.
  Each has an `id`, a `relation` (KEEPER for the keeper), and the ids of their
  `parent` and `spouse` in `people`, or None."""
  people = list(people)
  a, b = viewer.relation, person.relation
  if viewer.id == person.id:
    return None
  if a.kind == 'keeper':
    return b.name
  above, below = parent_of(viewer, people), parent_of(person, people)
  # Both of a couple go by the sibling here.
  one, other = married_to(viewer, people), married_to(person, people)
  viewer_id, person_id = (one or viewer).id, (other or person).id
  kinds = {a.kind, b.kind}
  unknown = (a.kind == 'sibling-spouse' and not one) or (b.kind == 'sibling-spouse' and not other)
  if viewer_id == person_id:
    kind = 'spouse'
  elif above and above.id == person_id:
    kind = 'parent'
  elif below and below.id == viewer_id:
    kind = 'child'
  elif unknown and kinds & {'sibling', 'nibling'}:
    kind = None  # it could be their own
  elif a.kind == b.kind == 'nibling':
    kind = None
    if above and below:
      same = above.id == below.id
      brothers = above.relation.kind == below.relation.kind == 'sibling'
      kind = 'sibling' if same else 'cousin' if brothers else None
  else:
    kind = ALWAYS.get((a.kind, b.kind))
    if above:
      kind = kind or UP.get((a.kind, above.relation.kind, b.kind))
    if below:
      kind = kind or DOWN.get((a.kind, b.kind, below.relation.kind))
  return NAMES.get((kind, b.sex))
