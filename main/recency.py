# coding: utf-8
"""How recent a player's last match is, as a small 4-bar meter next to their
name in the ranking (Lipis: subtle, and no dates). Plain maths, no App Engine.
"""

from datetime import date

# Days since the last match -> bars lit (out of BARS). Past the last step a
# single bar stays lit, so the meter never reads as empty or broken.
BARS = 4
STEPS = (
  (7, 4),   # this week
  (14, 3),  # last two weeks
  (30, 2),  # this month
)


def days_since(seen, today=None):
  if not seen:
    return None
  return max(0, ((today or date.today()) - seen).days)


def level(seen, today=None):
  """Bars lit (1-4) for the last-match date `seen`, or 0 with no match."""
  days = days_since(seen, today)
  if days is None:
    return 0
  for limit, bars in STEPS:
    if days <= limit:
      return bars
  return 1
