"""What there is to drink, as ads on Poures TV (Lipis, 2026-12-31: "start advertising drinks as
well", "what people gonna bring").

1. The bar has one chair, and it is reserved: whoever runs the channel sits in it, with a rum. It
   is filmed like the cologne of No. 1 (tv_number_one.py), because it is for whoever runs after
   them. What they are called is their place on the ranking at this moment, and under it is how
   far it is to the top. Once they are on top themselves, the chaser is No. 2.
2. They are drawn, and nobody has drawn them: the browser makes the picture out of the photo of
   their profile (templates/tv/spot/chaser.html). So there is nobody's face in here, and nobody
   gets a glass in the hand on a photo. Without a photo the chair is empty, and still reserved.
3. Before a night on which everybody brings their own (bags.py), the bar has what is coming to
   the table: the bottles, and how many of each. Never who brings them, here either.

A visitor sees none of it, and the kids' channel has no ads. The bottles keep their own labels.
Nobody has paid for that, and nobody says what they cost."""

import collections

import bags
import branches
import clubs
from i18n import gettext as _
import poker_store

from .tv_number_one import page_of
from .tv_reunion import about
from .tv_reunion import tonight
from .tv_spots import ranked
from .tv_spots import spot

SHELF = 5  # different bottles; then it only says how many more there are


@spot('chaser', clubs.TENNIS, 'THE CHASER', 'Στο μπαρ', seconds=16)
def chaser(viewer):
  """The rum of whoever sits in the chair."""
  # Whoever isn't on the ranking runs after nobody, so that is where to look for them.
  floors = ranked() if viewer.in_crew else []
  sitter_db = branches.BRANCHES['tv'].holder(floors)
  if not sitter_db or len(floors) < 2:
    return None
  at = [db.key for db in floors].index(sitter_db.key)
  far = max(1, round(abs(sitter_db.elo - floors[0 if at else 1].elo)))
  if not at:
    line = _('Ο chaser είναι το No. 2, {elo} Elo πίσω.', elo=far)
  elif at == 1:
    line = _('Παλαιωμένο στη δεύτερη θέση. {elo} Elo ως την κορυφή.', elo=far)
  else:
    line = _('Παλαιωμένο στο No. {n}. {elo} Elo ως την κορυφή.', n=at + 1, elo=far)
  return dict(
    near=viewer.near(sitter_db),
    url=page_of(sitter_db),
    why=_('Το βλέπεις γιατί η καρέκλα είναι κρατημένη για σένα.')
    if viewer.is_me(sitter_db)
    else _('Το βλέπεις γιατί όλοι κάποιον κυνηγάμε.'),
    news=_('Ρεζερβέ για το No. {n}: {name}', n=at + 1, name=sitter_db.nickname),
    db=sitter_db,
    place=at + 1,
    line=line,
    face=sitter_db.avatar_url_size(640) if sitter_db.has_photo() else None,
  )


@spot('bottles', clubs.POKER, 'OPEN BAR', 'Τι έρχεται στο τραπέζι', seconds=14)
def bottles(viewer):
  """What everybody has said that they bring to the night that is ahead, together."""
  night = tonight(viewer)
  night_db = poker_store.special_night() if night else None
  if not night or not poker_store.packs_bags(night_db):
    return None
  brought = collections.Counter(key for bag in (night_db.bags or {}).values() for key in bag)
  tablets = brought.pop(bags.TABLET, 0)
  # The most of them first, and then as they stand in the shop.
  shelf = [(bags.BOTTLES[key], brought[key]) for key in bags.BOTTLES if brought[key]]
  shelf.sort(key=lambda row: -row[1])
  kinds = collections.Counter()
  for bottle, count in shelf:
    kinds[bottle.kind] += count
  said = ', '.join('%s ×%d' % (_(bags.KINDS[kind]), count) for kind, count in kinds.most_common())
  return about(
    night,
    _('Το βλέπεις γιατί κάποιος πρέπει να φέρει και πάγο.'),
    _('Στο τραπέζι απόψε: {what}', what=said or _('πάγος, προς το παρόν')),
    shelf=shelf[:SHELF],
    more=sum(count for _bottle, count in shelf[SHELF:]),
    total=sum(kinds.values()),
    times=poker_store.own_drinks(night_db),
    tablets=tablets,
  )
