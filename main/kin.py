"""What everyone in the family is to everyone else (family.py), worked out from
what they are to its keeper: the keeper's mother sees the keeper's sister as a
daughter.

Only what is certain. A grandmother can be from either side, and a child can
have another parent than the keeper's partner, so there it says nothing (None)
and the page falls back on what they are to the keeper. Of a child the keeper
can say who else in the family is the parent (`parent`), which settles most.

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
PARENTS = ('spouse', 'partner', 'sibling', 'sibling-in-law')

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

COUPLE = ('spouse', 'partner')
# (who looks, whom they see): what that one is to them, where it is always so.
ALWAYS = {
  ('parent', 'keeper'): 'child',
  ('parent', 'sibling'): 'child',
  ('parent', 'child'): 'grandchild',
  ('parent', 'spouse'): 'child-in-law',
  ('sibling', 'keeper'): 'sibling',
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
  ('nibling', 'sibling', 'grandparent'): 'great-grandparent',
  ('child', 'spouse', 'parent-in-law'): 'grandparent',
  ('child', 'partner', 'parent-in-law'): 'grandparent',
}
# and (who looks, the child, its parent) for a child that is seen.
DOWN = {
  ('parent', 'nibling', 'sibling'): 'grandchild',
  ('sibling', 'nibling', 'sibling'): 'nibling',
  ('grandparent', 'nibling', 'sibling'): 'great-grandchild',
  ('parent-in-law', 'child', 'spouse'): 'grandchild',
  ('parent-in-law', 'child', 'partner'): 'grandchild',
}


def seen_by(viewer, person, people):
  """The name of what `person` is to `viewer`, or None when it isn't certain.
  Each has an `id`, a `relation` (KEEPER for the keeper) and a `parent`: the id
  of somebody in `people`, or None."""
  a, b = viewer.relation, person.relation
  if viewer.id == person.id:
    return None
  if a.kind == 'keeper':
    return b.name
  by_id = {one.id: one for one in people}
  above, below = by_id.get(viewer.parent), by_id.get(person.parent)
  above = above if a.kind in CHILDREN else None
  below = below if b.kind in CHILDREN else None
  if above and above.id == person.id:
    kind = 'parent'
  elif below and below.id == viewer.id:
    kind = 'child'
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
