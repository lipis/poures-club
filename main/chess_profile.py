"""The chess profile of a player (Lipis, 2026-12-30: "we are the chess gods"): what there is
about their chess, and nothing else.

1. Their flag there: any in the world, with one tap that is saved at once
   (control/chess_profile.py). It starts as the one of their chess.com account
   (chess_club.lookup), and until that is known they play for the club, which has a flag of
   its own (flags.OURS). Where they live is nobody's business, and it doesn't say.

All of it is pure."""

import flags

# On top of the list, for whoever doesn't look for one: the club, and where the champions and
# whoever we watch come from.
FIRST = 'poures gr no us ru in uz am ua nl fr cn hu pl az es de gb-eng rs ge cu ar'.split()


def flag_of(user_db):
  """The flag next to their name on the pages of chess."""
  return user_db.chess_flag or flags.OURS


def clean_flag(value):
  """What they tapped, or '' for what isn't there."""
  return value if value == flags.OURS else flags.clean(value)
