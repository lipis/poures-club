"""The real ads of Poures TV: what somebody of the club does out there, for a living.

Nobody pays for them and nobody asks for anything. They say what the company says of itself on
its own site and no more: no offer, no price and nobody's opinion. The drawings and the letters
are ours. Each of them says on the screen that it is a real one, and nowhere whose it is. A tap
opens their site, in a window of its own, so that the TV stays on.

EverCraft looks after boats. One ad is the plan of a yacht that gets its colours and floats, as
their site begins: every job starts with a plan. In the other one a potato polishes a hull until
the name on it can be read."""

from i18n import get_lang
from i18n import gettext as _

from .tv_spots import SALE
from .tv_spots import spot

EVERCRAFT = 'https://evercraft.gr/'

# On the plan, where its number is.
PARTS = (
  'Κατάρτι & εξαρτία',
  'Συντήρηση & επισκευή teak',
  'Γυάλισμα & προστασία',
  'Γάστρα, υφαλοχρώματα & βαφές',
  'Ανακατασκευές',
)


def evercraft(**show):
  """One of theirs. Their site has a page in Greek and one in English."""
  return dict(
    show,
    near=SALE,
    url=EVERCRAFT if get_lang() == 'el' else EVERCRAFT + 'en/',
    why=_('Το βλέπεις γιατί η EverCraft είναι κάποιου από το club.'),
    news='',
  )


@spot('yacht', None, 'EVERCRAFT', 'Στη θάλασσα', seconds=16)
def yacht(viewer):
  return evercraft(parts=PARTS)


@spot('shine', None, 'EVERCRAFT', 'Η Λάμψη', seconds=14)
def shine(viewer):
  return evercraft()
