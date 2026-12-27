"""The hand that the host of a poker night plays against Gus Hansen once it is over
(poker_gus.py has the hands and the rules), on the night's own page.

It is in the live part of the night (control/poker.py, poker/gus.html): every tap moves the
night's step, so the phones of everybody else ask for it again and see the same as the
host, the cards, who shouts what, the move, and then what Gus had. What nobody may know
yet is not in the page at all, so there is nothing to find in it before the move."""

from google.appengine.ext import deferred

import i18n
from i18n import gettext as _
import legends
import model
import poker
import poker_gus
import poker_house
import poker_store
import push

# How long a phone that asks for it again still sees it happen, in seconds: the deal,
# and the reveal. Later it finds everything already on the table.
FRESH = {'thinking': 6, 'done': 20}
WHOLE = 24 * 60 * 60  # seconds after the move, for all of it. Then it is one line.
PHOTO = legends.GUS.photos[0]
TALLEST = 9  # chips, in the tower of the biggest stack of the table

# What came of it, by the move and whether it beat him.
TITLES = {
  (poker_gus.GO, True): '{name} κέρδισε τον Gus Hansen!',
  (poker_gus.STAY, True): '{name} γλίτωσε από τον Gus Hansen!',
  (poker_gus.GO, False): 'Ο Gus Hansen το πήρε, όπως και το 2007.',
  (poker_gus.STAY, False): 'Ο Gus Hansen το πήρε χωρίς μάχη.',
}
# What it means for the hand of their place.
STAKES = {
  'swap': 'Με μια νίκη αλλάζει ένα φύλλο.',
  'deal': 'Με μια νίκη παίρνει φύλλα.',
  'won': 'Τώρα αλλάζει ένα φύλλο.',
  'lost': 'Τα φύλλα μένουν όπως είναι.',
  'try': 'Σε αληθινή βραδιά, εδώ αλλάζεις ένα φύλλο.',
}


###############################################################################
# A hand, as the page shows it
###############################################################################
def table_text(hand):
  if hand.table == poker_gus.FINAL:
    return _('Τελικό τραπέζι')
  if hand.table == poker_gus.ON_TV:
    return _('Το τραπέζι της τηλεόρασης')
  return _('Τραπέζι {n}', n=hand.table) if hand.table else ''


def facts(hand):
  """When and where: [(icon, text)]."""
  lines = [('calendar-event', i18n.format_date(hand.day))]
  if hand.table:
    lines.append(('geo-alt', table_text(hand)))
  if hand.left:
    everybody = i18n.format_number(poker_gus.ENTRIES)
    lines.append(('people', _('{n} από {all} παίχτες', n=hand.left, all=everybody)))
  if hand.blinds:
    small, big, ante = map(i18n.format_number, hand.blinds)
    lines.append(('coin', 'Blinds %s / %s, ante %s' % (small, big, ante)))
  return lines


def move_view(move, about=False):
  """'All in', and how many chips."""
  what, chips = move
  return {'what': what, 'chips': chips_text(chips, about) if chips else ''}


def chips_text(chips, about=False):
  return ('~' if about else '') + i18n.format_number(chips)


def stacks_view(stacks):
  """Everybody's chips, each with a tower as tall as they are many."""
  if not stacks:
    return {'counted': '', 'yours': None, 'his': None, 'others': []}
  known = [stacks.yours, stacks.his, *(chips for _name, chips in stacks.others)]
  known = [chips for chips in known if chips]

  def tower(chips):
    # One alone has nothing to be taller than.
    tall = max(1, round(TALLEST * chips / max(known))) if chips and len(known) > 1 else 0
    return chips and {'text': chips_text(chips, stacks.about), 'tower': tall}

  return {
    'counted': _(poker_gus.COUNTED[stacks.when]),
    'yours': tower(stacks.yours),
    'his': tower(stacks.his),
    'others': [(name, tower(chips)) for name, chips in stacks.others],
  }


def before(hand):
  """What everybody sees before the move."""
  about = bool(hand.stacks and hand.stacks.about)
  return {
    'number': poker_gus.HANDS.index(hand) + 1,
    'numbers': len(poker_gus.HANDS),
    'facts': facts(hand),
    'scene': _(hand.scene),
    'yours': hand.yours,
    'board': [(card, 'up') for card in hand.board[: hand.shown]] + [(None, '')] * (5 - hand.shown),
    'stacks': stacks_view(hand.stacks),
    'go': move_view(hand.go, about),
    'stay': move_view(hand.stay),
  }


def turned(hand):
  """The five places of the board after the move, and when each card comes, in seconds
  after it: Gus answers, turns his own over, and the rest come as they do on TV, the
  last two by themselves. Returns ([(card, how it looks, when)], when it's all over)."""
  cards, at = [], 3.4
  for place in range(5):
    if place >= len(hand.board):
      cards.append((None, '', 0))  # Gus threw his away, so nobody dealt it
    elif place < hand.shown:
      cards.append((hand.board[place], 'up', 0))
    else:
      alone = place > 2 and place > hand.shown
      at += 0.1 if not hand.board[place][0] else 1.4 if alone else 0.3
      cards.append((hand.board[place], 'new', round(at, 1)))
  return cards, round(at + 1.1, 1)


def crowd_text(hand, gus):
  """What the table shouted, and how that went."""
  crowd = poker_gus.crowd(gus['shouts'])
  if crowd == 'both':
    return _(poker_gus.CROWD_SPLIT, go=hand.go[0], stay=hand.stay[0])
  if not crowd:
    return ''
  line = poker_gus.CROWD[crowd == poker_gus.right(hand), crowd == gus['move']]
  return _(line, move=(hand.go if crowd == poker_gus.GO else hand.stay)[0])


def after(hand, gus, name):
  """What the move brought to light, on top of before()."""
  about = bool(hand.stacks and hand.stacks.about)
  board, over = turned(hand)
  seat = poker_gus.SEATS[hand.seat]
  answer = move_view(hand.gus)
  skipped = gus['move'] == poker_gus.STAY and hand.go[0] != poker_gus.CALL
  return {
    'move': gus['move'],
    'won': gus['won'],
    'title': _(TITLES[gus['move'], gus['won']], name=name),
    'his': hand.his,
    'board': board,
    'over': over,
    'did': move_view(hand.go if gus['move'] == poker_gus.GO else hand.stay, about),
    'then': move_view(hand.go, about),
    'answer': answer,
    # Nobody answers a fold: on the table it says that this was then.
    'reply': {**answer, 'what': '2007: ' + answer['what']} if skipped else answer,
    'told': _(hand.told),
    'odds': hand.odds,
    'crowd': crowd_text(hand, gus),
    'clock': '%d:%02d' % divmod(poker_gus.seconds(gus), 60),
    'seat': seat,
    'seat_line': _(seat.line) if seat.line else '',
    'book': (poker_gus.BOOK, poker_gus.BOOK_URL),
    'in_book': hand.book,
    'book_has': poker_gus.IN_THE_BOOK,
    # A suit or a card that nobody wrote down.
    'gaps': not all(rank and suit for rank, suit in (*hand.yours, *hand.his, *hand.board)),
  }


###############################################################################
# On the night's page
###############################################################################
def who(player_id, night_db, views):
  """Whoever plays, as the page shows them: a host may not have been at the table."""
  from .poker import player_view

  if player_id in views:
    return views[player_id]
  user_id = int(player_id[1:])
  user_db = model.User.get_by_id(user_id)
  return player_view({'id': player_id, 'user': user_id}, {user_id: user_db} if user_db else {})


def shouts_view(said, views):
  return {
    move: [views[one] for one, what in said.items() if what == move and one in views]
    for move in (poker_gus.GO, poker_gus.STAY)
  }


def seated(player):
  """What every look at it has: who sits down against Gus, and where that is."""
  return {
    'player': player,
    'event': poker_gus.EVENT,
    'entries': poker_gus.ENTRIES,
    'photo': PHOTO,
    'licence': legends.LICENCES[PHOTO.licence],
  }


def whole(night_db, views):
  """A hand that has been played, with everything on the table."""
  gus = night_db.gus
  hand = poker_gus.BY_KEY[gus['hand']]
  player = who(gus['player'], night_db, views)
  return {
    **seated(player),
    **before(hand),
    **after(hand, gus, player['name']),
    'shouts': shouts_view(gus['shouts'], views),
    'counts': not poker_gus.is_try(night_db),
  }


def recap(night_db):
  """A hand that was won, for the page where its card is swapped (control/poker_house.py):
  what they did, and what Gus did."""
  gus = night_db.gus if night_db else None
  return whole(night_db, {}) if gus and gus.get('won') else None


def plays(night_db):
  """The id of who gets the hand: whoever lives where the night was, or else its host."""
  if poker_gus.is_try(night_db):
    return poker.member_id(night_db.user_key.id()) if night_db.user_key else None
  owner_db = poker_house.owner(night_db)
  return poker.member_id(owner_db.key.id()) if owner_db else None


def stake(night_db, user_db, view):
  """The place of whoever plays with the hand it has now, and what this one does to it,
  or None. Everybody who can have a place sees it (control/poker_house.py)."""
  player_db = view['player']['user_db']
  if not poker_store.can_host(user_db) or not poker_store.can_host(player_db):
    return None
  house = poker_house.of(player_db)
  what, swap, night_id = '', None, night_db.key.id()
  if view['state'] != 'done':
    what = 'swap' if house.cards else 'deal'
  elif not view['won']:
    what = 'lost' if house.cards else ''
  elif poker_gus.is_try(night_db):
    what = 'try'
  elif house.cards and night_id in house.waiting:
    what = 'won'
  else:
    swap = poker_house.swap_of(player_db, night_id)
  if not what and not swap:
    return None
  return {
    'house': house,
    'words': _(STAKES[what]) if what else '',
    'swap': swap,
    'open': what == 'won' and view['mine'],
  }


def panel(night_db, user_db, now, views):
  """The hand of a closed night as this visitor sees it, or None. views: {player id: what
  the page shows of them}. Its state is 'offer' (nobody but those who were there sees
  that one), 'thinking', 'done' or, a day later, 'old'."""
  gus = night_db.gus
  offered = poker_gus.offered(night_db, now)
  if night_db.status != 'closed' or not (gus or offered):
    return None
  me = poker_store.me_id(user_db, night_db)
  is_try = poker_gus.is_try(night_db)
  # A demo is for whoever runs the club: the one who presses is the one who plays.
  tries = is_try and poker_store.is_host(user_db, night_db)
  player_id = gus['player'] if gus else me if tries else plays(night_db)
  there = bool(me and poker.find(night_db.players, me))
  if offered:
    if not player_id or not (there or me == player_id):
      return None
    view = {'state': 'offer', 'mine': me == player_id, **seated(who(player_id, night_db, views))}
    return {**view, 'stake': stake(night_db, user_db, view)} if view['player']['user_db'] else None

  if gus.get('move'):
    view = {'state': 'done', 'again': tries, **whole(night_db, views)}
  else:
    said = poker_gus.voices(night_db, now)
    view = {
      'state': 'thinking',
      **seated(who(player_id, night_db, views)),
      **before(poker_gus.BY_KEY[gus['hand']]),
      'shouts': shouts_view(said, views),
      'my_shout': said.get(me),
      'shouts_too': there and me != player_id,
    }
  view['mine'] = me == player_id
  view['at'] = gus['moved'] if gus.get('move') else gus['dealt']
  view['gone'] = int((now - poker.parse_time(view['at'])).total_seconds())
  view['fresh'] = view['gone'] < FRESH[view['state']]
  view['stake'] = stake(night_db, user_db, view)
  if view['state'] == 'done' and view['gone'] > WHOLE:
    view['state'] = 'old'
  return view


def tap(night_db, user_db, what, form, now):
  """The host sits down, the others shout and the host moves. Returns an error code, or
  None."""
  me = poker_store.me_id(user_db, night_db)
  if not me or night_db.status != 'closed':
    return 'not-yours'
  move = form.get('move')
  if what == 'gus-shout':
    return poker_store.change(night_db, lambda db: poker_gus.shout(db, me, move))[1]
  if what == 'gus-move':
    night_db, error = poker_store.change(night_db, lambda db: poker_gus.move(db, me, move, now))
    if not error and night_db.gus['won']:
      poker_house.won(night_db)  # one swap, however many times they tap
    return error

  if poker_gus.is_try(night_db):
    if not poker_store.is_host(user_db, night_db):
      return 'not-yours'
    hand = poker_gus.pick_demo((night_db.gus or {}).get('seen', []))
    return poker_store.change(night_db, lambda db: poker_gus.deal(db, hand, me, now))[1]
  if not poker_gus.offered(night_db, now):
    return None if night_db.gus else poker_gus.NOT_NOW  # a second tap
  if me != plays(night_db):
    return 'not-yours'
  hand = poker_gus.pick([db.gus['hand'] for db in poker_store.played() if db.gus])
  night_db, error = poker_store.change(night_db, lambda db: poker_gus.deal(db, hand, me, now))
  if not error and night_db.gus['dealt'] == poker.stamp(now):
    deferred.defer(push.gus_dealt, night_db.key)
  return error


def step(night_db, now):
  """What the phones compare on top of the night's own step: the voices of a demo come
  without a tap."""
  if poker_gus.is_try(night_db) and poker_gus.thinking(night_db):
    return 'v%d' % len(poker_gus.voices(night_db, now))
  return ''
