"""The easter eggs that depend on data: the bagel and the white rabbit. The
rest (the potato and its words) is all in script/site/eggs.ts. Nothing on the
site mentions any of them (Lipis, 2026-12-23)."""

import re

import clubs
import meetings

# The site keeps sets, not games: so many sets to nothing is bagel enough,
# and so is a comment that brags about a 6-0.
BAGEL_SETS = 3
BAGEL_COMMENT = re.compile(r'(?<![\d-])(6\s*[-–]\s*0|0\s*[-–]\s*6)(?![\d-])|bagel|κουλούρ', re.I)

# What the shaman says to a member who catches the rabbit: one a week.
SHAMAN_SAYS = (
  'Το κουτάλι δεν υπάρχει. Το deadline υπάρχει.',
  'Ο agent που συμφωνεί πάντα μαζί σου, δεν διάβασε τον κώδικα.',
  'Πριν ζητήσεις το επόμενο feature, κλείσε το προηγούμενο tab.',
  'Κάθε νεκρό pixel ήταν κάποτε μια πολύ καλή ιδέα.',
  'Το bug δεν κρύβεται. Περιμένει την Παρασκευή.',
)


def bagel(match_db):
  """Whether the loser of this match takes a bagel home."""
  return bool(
    (match_db.player2_sets == 0 and match_db.player1_sets >= BAGEL_SETS)
    or BAGEL_COMMENT.search(match_db.comments or '')
  )


def rabbit_is_out(now):
  """On Wednesdays from 22:00 Greek time, for as long as a meeting of the
  Agents would be on."""
  return meetings.slot_start(clubs.AGENTS, now) <= now


def shaman_says(now):
  week = meetings.to_local(now - meetings.STILL_ON).isocalendar().week
  return SHAMAN_SAYS[week % len(SHAMAN_SAYS)]
