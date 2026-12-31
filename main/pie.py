"""The pie of the new year (βασιλόπιτα), on the table of the night that begins with it: a slice
for everybody, and a coin in one of them. Whoever finds it has the luck of the whole year.

- It is there from the change of the year on, next to the glasses (poker/night_glasses.html), and
  nobody is told before. One tap bites into the own slice. Whoever runs the night bites for the
  guests who have no account.
- Nobody knows where the coin is, the site neither: at every bite, whoever hasn't bitten yet has
  the same chance. So there is always one who finds it, the last one at the latest, and whoever
  sits down in the middle of it is in on it too. Once it's found the rest is only pie.
- It has nothing to do with the game: no chips, no Elo.

A night keeps {player id: True for the coin, False for nothing} in `slices`."""

import random


def bite(slices, who, players, roll=random.random):
  """The slices after `who` has had theirs."""
  slices = dict(slices or {})
  left = [player['id'] for player in players if player['id'] not in slices]
  if who in left and not lucky(slices):
    slices[who] = roll() * len(left) < 1
  return slices


def lucky(slices):
  """Who has the coin, if anybody has found it."""
  return next((who for who, is_coin in (slices or {}).items() if is_coin), None)


def next_slice(slices, players, me, is_host):
  """The player whose slice waits for a tap of whoever looks: their own first, and then those of
  the guests, for whoever runs the night. None once the coin is found."""
  if lucky(slices):
    return None
  for player in sorted(players, key=lambda player: player['id'] != me):
    is_ours = player['id'] == me or (is_host and not player['user'])
    if is_ours and player['id'] not in (slices or {}):
      return player['id']
  return None
