"""The looks the site puts on by itself for a part of the year. Looks only:
nothing here ever touches a ranking, an Elo or money.

The Poker pages wear Christmas trees and lights for the whole of December
(Lipis, 2026-12-22, issue 236).
"""

# Every page of the Poker club: its own page, the house rules and the nights.
POKER_PAGES = ('club_poker', 'rules_poker')
POKER_NIGHTS = 'poker_'


def is_poker(endpoint):
  endpoint = endpoint or ''
  return endpoint in POKER_PAGES or endpoint.startswith(POKER_NIGHTS)


def poker_christmas(endpoint, today):
  """True on a Poker page in December; today is the day in Greece."""
  return today.month == 12 and is_poker(endpoint)
