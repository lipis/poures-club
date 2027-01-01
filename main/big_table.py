"""The big table: a poker night on a huge screen in its room, for the table to look at and not
for whoever is at home (that is poker_tv.py). Plain module: no App Engine imports.

It is the table itself, from above and as big as the screen: everybody in the seat that they
have, with the card of that seat, their chips in front of them, and the clock in the middle. The
fewer they are, the bigger they get, and the last two are face to face. Whatever somebody taps on
a phone is a picture of a comic over the whole screen for a few seconds (BOOMS).

It is for every night, a cash game or a tournament, and it goes by what the table taps. A screen
hangs where anybody in the house sees it, so everybody on it is their character, and there is no
name of theirs, no place and no amount of money. The chips are as many as poker_tv.stacks() says,
and the levels of a tournament are in chips too, as they are on the table."""

from collections import namedtuple
from datetime import timedelta

import poker
import poker_tour
import poker_tv

STAYS = timedelta(hours=2)  # that the winner is on the screen, once it is over

# What it sounds like. The city speaks English, as everywhere on the night.
BOOMS = {
  poker_tv.SITS: 'ZOOM!',
  poker_tv.AGAIN: 'BOING!',
  poker_tv.MORE: 'KA-CHING!',
  poker_tv.BUSTED: 'SPLAT!',
  poker_tv.LEAVES: 'WHOOSH!',
}
WORDS = {**poker_tv.WORDS, poker_tv.BUSTED: 'IS MASHED', poker_tv.MORE: 'TAKES MORE CHIPS'}

# table: 1.. or None. card: what is on the card of their seat, '' without one. place: how they
# finished in a tournament, once nobody can come in any more.
Seat = namedtuple('Seat', 'who table card state chips place')


def card_of(seat):
  return 'A' if seat == 1 else str(seat) if seat else ''


def seats(players, actions, is_tour, places=None):
  """Everybody of the night, in the order that they sit: 'in', 'out', or 'due' for whoever said
  that they come and has no chips yet."""
  states = {seat.who: seat.state for seat in poker_tv.seats(players, actions)}
  chips, found = poker_tv.stacks(actions), []
  for player in players or []:
    who, seat, table = player['id'], player.get('seat'), player.get('table')
    if not is_tour:
      table = poker.table_of(seat)
      seat = (seat - 1) % poker.SEATS + 1 if seat else None
    found.append((
      (table or 99, seat or 99, player.get('at') or ''),
      Seat(who, table, card_of(seat), states[who], chips.get(who, 0), (places or {}).get(who)),
    ))  # fmt: skip
  return [seat for _order, seat in sorted(found, key=lambda one: one[0])]


def places(actions, clock, setup, now, deal=None):
  """{player id: place} of whoever is out of a tournament for good, and of the winner."""
  clock = poker_tour.normalize(clock, setup, now)
  if poker_tour.late_open(clock, setup) and not poker_tour.finished(actions, deal):
    return {}
  return {
    who: place for place, them in poker_tour.standings(actions, deal) if place for who in them
  }


def winner(players, actions, is_tour, deal=None):
  """Who has won it, None while they play, and also when nobody has."""
  if not is_tour:
    return poker_tv.champion(players, actions)
  if not poker_tour.finished(actions, deal):
    return None
  _place, them = poker_tour.standings(actions, deal)[0]
  return them[0] if them else None


def level(clock, setup, actions, now, payouts=None, deal=None):
  """The level of a tournament as its screen counts it down."""
  clock = poker_tour.normalize(clock, setup, now)
  no, levels = clock['level'], setup['levels']
  pot, lines, _out, _wrong = poker_tour.replay(actions)
  playing = [line for line in lines.values() if line['playing']]
  paid = len([cents for cents in poker_tour.payouts(pot, actions, payouts) if cents])
  closed = clock['started'] and not poker_tour.late_open(clock, setup)
  return {
    'no': no + 1,
    'blinds': list(levels[no]),
    'next': list(levels[no + 1]) if no + 1 < len(levels) else None,
    'left': int(max(0, clock['left']) * 1000),
    'length': setup['minutes'] * 60 * 1000,
    'started': bool(clock['started']),
    'running': poker_tour.running(clock) and not poker_tour.finished(actions, deal),
    'rest': bool(clock['break']),
    'restIn': poker_tour.break_in(clock, setup),
    'addon': poker_tour.addon_open(clock, setup),
    'average': sum(line['chips'] for line in lines.values()) // len(playing) if playing else 0,
    # The next one out is the last who gets nothing.
    'bubble': bool(closed and paid > 1 and len(playing) == paid + 1),
  }


def news(actions, last=4):
  """The last things that happened, the newest first."""
  return poker_tv.events(actions)[: -last - 1 : -1]
