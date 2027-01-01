"""Stoixismash, the one place for every bet: its page /stoixismash/, what the other pages show of
it, and the taps. The page has the court where somebody makes a new bet, and under it all that
there are, whatever they are for: a dinner between the two who play (bets.py, with its pages in
bet.py) or euros of two others on a live match (slips.py). The free chips (chips.py) are on the
same court. The contract and the control room of its owner are in smash_office.py.

The bets on a demo (live_store.py) are here too, marked as what they are. They never count
together with the real ones: WORLDS. Those on a match off the tour (off_tour.py) do, and only say
where they belong."""

import collections
from datetime import datetime
import urllib.parse

import flask
import itsdangerous

import auth
import bets
import chips
import club_notify
import fans
import former
import live_store
import model
import off_tour
import poker_tour
import push
import slips
import stakes
import util

from i18n import gettext as _

from main import app
from .bet import BetForm

COIN = 5  # euros of one coin of the piles on the court, as in smash.ts
MOST_COINS = 20  # of a pile
MOST_CHIPS = 8  # of a pile, also there
GUEST_COOKIE = 'smash'  # whose chips a visitor has
GUEST_DAYS = 400
DINNER, EUROS, CHIPS = 'dinner', 'euros', 'chips'  # what a bet is for, and how the address says it
WORLDS = (False, True)  # whether a bet is on a demo, for each of the two kinds


def show_slips():
  """Whether whoever is looking hears about the money at all."""
  return slips.can_see(auth.current_user_db())


def slip_url(shown, **kwargs):
  """The place of a slip on the page."""
  return flask.url_for('stoixismash', _anchor='slip-%d' % shown.db.key.id(), **kwargs)


def score_text(live_db, players):
  """'6–4 3–2 40–30', the numbers of the first of these two first."""
  text = live_store.score_of(live_db, datetime.utcnow()).text() or '0–0'
  if players[0].key == live_db.player1_key:
    return text
  return ' '.join('–'.join(one.split('–')[::-1]) for one in text.split())


def coins(euros):
  return min(max(1, round(euros / COIN)), MOST_COINS)


def until_text(until=None):
  """When the till shuts, in words."""
  return {
    stakes.HALF: _('Το ταμείο κλείνει στη μέση του 1ου σετ.'),
    stakes.SET: _('Το ταμείο κλείνει με το τέλος του 1ου σετ.'),
    stakes.MATCH: _('Το ταμείο κλείνει όταν ο αγώνας έχει σχεδόν κριθεί.'),
  }[until or slips.until()]


def piles(amount):
  """[(chip, how many)] of an amount, as the page draws them: a pile of each of the poker chips,
  the biggest first."""
  found = chips.pieces(amount)
  return [(value, min(found.count(value), MOST_CHIPS)) for value in reversed(poker_tour.CHIPS)]


def chip_sides(live_db):
  """The two sides of a live match for whoever has only the chips, or None."""
  user_db = auth.current_user_db()
  if slips.can_see(user_db, live_db.demo) or user_db and user_db.key in live_db.player_keys:
    return None
  return slips.sides(live_db)


# What the homepage, a live match, a bet and a head-to-head have of it: whoever is looking, the
# two sides of the match to tap (None when they can't put anything on it), whether that is for
# the free chips, what waits for their answer, and the rest to show.
Table = collections.namedtuple('Table', 'me sides in_chips asks shown')


def _table(me_db, all_slips, shown, live_db):
  sides, in_chips = None, bool(live_db) and not slips.can_see(me_db, live_db.demo)
  if in_chips:
    sides = chip_sides(live_db)
  elif live_db:
    players = former.there(live_db.player_keys)
    if not slips.problem(all_slips, me_db, players, live_db):
      sides = slips.sides(live_db, players)
  asks = [one for one in shown if slips.waits_for(one, me_db)]
  return Table(me_db, sides, in_chips, asks, [one for one in shown if one not in asks])


def on_homepage(live_db=None):
  """What is theirs, and the match that is on there."""
  me_db = auth.current_user_db()
  if not slips.is_member(me_db):
    return None
  all_slips = {demo: slips.known_to(me_db, demo) for demo in WORLDS}
  shown = [one for some in all_slips.values() for one in slips.for_home(some, me_db)]
  return _table(me_db, all_slips[_is_demo(live_db)], shown, live_db)


def on_match(first_db, second_db):
  """What these two play now on the tour: its sides, and the slips on it that wait or are on."""
  me_db, keys = auth.current_user_db(), {first_db.key, second_db.key}
  if not slips.can_see(me_db):
    return None
  all_slips = slips.everything()
  shown = [
    one
    for one in slips.seen_by(all_slips, me_db)
    if one.stage in slips.LIVE and not one.sign and {p.key for p in one.players} == keys
  ]
  return _table(me_db, all_slips, shown, live_store.of_players(keys))


def on_live(live_db):
  """The same for the page of a live match, whichever it is. That of a demo has how they went too:
  there is no other page for that."""
  me_db = auth.current_user_db()
  if not slips.can_see(me_db, live_db.demo):
    return None
  all_slips = slips.everything(live_db.demo)
  shown = [
    one
    for one in slips.seen_by(all_slips, me_db)
    if live_db.demo or (one.stage in slips.LIVE and slips.is_on(one, live_db))
  ]
  return _table(me_db, all_slips, shown, live_db)


def bet_between(first_db, second_db):
  """The bet for a dinner that these two have on, or None."""
  if not bets.can_see(auth.current_user_db()):
    return None
  for bet in bets.everything():
    if bet.stage == 'on' and bets.is_in(bet, first_db) and bets.is_in(bet, second_db):
      return bet
  return None


def is_dinner(one):
  """Whether a bet of the page is for a dinner (bets.One), and not for euros (slips.One)."""
  return isinstance(one, bets.One)


def whatsapp(shown):
  """Opens the chat with whoever was asked, or WhatsApp to pick it when whoever is looking
  doesn't see their phone. The link is the page with the yes and the no."""
  me_db, friend_db = auth.current_user_db(), shown.friend
  chat = friend_db.whatsapp_url() if me_db.sees_phone_of(friend_db) else ''
  offer = push.slip_signed(shown, push.slip_offer(shown))
  text = 'Stoixismash! %s %s%s' % (offer, util.site_root(), slip_url(shown))
  return '%s?text=%s' % (chat or 'https://wa.me/', urllib.parse.quote(text, safe=''))


def chips_gift():
  """What whoever is looking starts with, or did before they were on the roster."""
  me_db = auth.current_user_db()
  return chips.gift(me_db, fans.find(me_db))


app.jinja_env.globals.update(
  chips=chips,
  chips_gift=chips_gift,
  slips=slips,
  stakes=stakes,
  show_slips=show_slips,
  slip_url=slip_url,
  slip_coins=coins,
  slip_piles=piles,
  slip_until=until_text,
  slip_score=score_text,
  slip_whatsapp=whatsapp,
  slips_on_homepage=on_homepage,
  slips_on_match=on_match,
  slips_on_live=on_live,
  chip_sides=chip_sides,
  bet_between=bet_between,
  is_dinner=is_dinner,
)


###############################################################################
# The page
###############################################################################
def _player(name):
  """Whoever slips.name_of() means, or None."""
  if not name or not name.startswith(former.GUEST):
    return model.User.get_by('username', name) if name else None
  guest = name.removeprefix(former.GUEST)
  is_name = guest and off_tour.first_name(guest) == guest
  return former.Guest(former.guest_key(guest)) if is_name else None


def _players(*names):
  """The two of a match by their names, or None."""
  player_dbs = [_player(name) for name in names]
  if not all(player_dbs) or player_dbs[0].key == player_dbs[1].key:
    return None
  return player_dbs


def _ways(me_db, for_euros):
  """What they can bet for: a dinner on the matches that they play themselves, euros on the ones
  of two others, and the free chips, which everybody has. for_euros: the ones that are on now and
  they could put euros on. The Tennis club has a place for those also when there is none."""
  found = [CHIPS]
  if (for_euros or slips.can_see(me_db)) and not slips.is_out(me_db):
    found.insert(0, EUROS)
  if bets.can_see(me_db) and bets.can_take_part(me_db):
    found.insert(0, DINNER)
  return found


@app.route('/stoixismash/')
@app.route('/stoixismash/<username1>/<username2>/')
def stoixismash(username1=None, username2=None):
  """Every bet that there is, and the court for a new one. What that is for may be in the address.
  Without it the euros come first while there is a match to put them on, then the dinner, and
  whoever has none of the two gets the chips.

  For euros and chips the court has the match of the address, with the first of the two picked
  already, or the one that is on now, the favorite first. In the address there may also be the
  euros and whom to ask. The page asks for itself again every few seconds (site/smash.ts).
  Whoever isn't in the Tennis club has only the chips, and sees no euros but those on a demo."""
  me_db, args, named = auth.current_user_db(), flask.request.args, None
  if username1:
    named = _players(username1, username2) or flask.abort(404)
  # Of the dinners, a member whose clubs are not tennis sees the ones that they are invited to.
  all_bets = bets.everything() if bets.can_see(me_db) else bets.dinners_of(me_db)
  all_slips = {demo: slips.known_to(me_db, demo) for demo in WORLDS}
  who = chips.who_is(me_db, guest())
  my_chips = {demo: chips.of(who, demo) for demo in WORLDS}
  on_now = {CHIPS: _matches_now()}
  on_now[EUROS] = [one for one in on_now[CHIPS] if slips.can_see(me_db, _is_demo(one[1]))]
  if named:
    now_db = slips.live_of(named, demo=True)
    on_court = {CHIPS: [(named, now_db)]}
    on_court[EUROS] = on_court[CHIPS] if slips.can_see(me_db, _is_demo(now_db)) else []
  else:
    on_court = on_now
  ways = _ways(me_db, on_court[EUROS])

  def court(way):
    """(the two on it, their live match, why they can't bet on it or None): the first one that
    they can bet on, or else the first."""
    found = []
    for players, live_db in on_court[way]:
      problem_of, mine = (chips.problem, my_chips) if way == CHIPS else (slips.problem, all_slips)
      why = problem_of(mine[_is_demo(live_db)], me_db, players, live_db)
      found.append((players, live_db, why))
    return min(found, key=lambda one: one[2] is not None, default=(None, None, slips.OFF))

  can_put = EUROS in ways and court(EUROS)[2] is None
  way = next((way for way in (CHIPS, DINNER, EUROS) if way in args and way in ways), None)
  if not way:
    way = EUROS if EUROS in ways and (named or can_put) else CHIPS if named else ways[0]
  in_chips = way == CHIPS
  players, live_db, problem = (None, None, None) if way == DINNER else court(way)
  sides = slips.sides(live_db, players) if players and not problem else None
  euros = args.get('euros', type=int) or (chips.LEAST if in_chips else stakes.START)
  is_demo = _is_demo(live_db)
  have = chips.count(me_db, fans.find(me_db), my_chips[is_demo])
  if sides:
    euros = min(max(euros, 1), have if in_chips else stakes.most(sides[0].percent))

  def url_of(way):
    """The same page for another one of the ways, and for the same match."""
    if players and way != DINNER:
      return court_url(*players, **({CHIPS: 1} if way == CHIPS else {}))
    return flask.url_for('stoixismash', **{way: stakes.START if way == EUROS else 1})

  friends = []
  if sides and not in_chips:
    friends = slips.friends(all_slips[is_demo], me_db, live_db)
  seen = [one for some in all_slips.values() for one in slips.seen_by(some, me_db)]
  waiting, big, on, over, album = _lists(me_db, [*seen, *all_bets])
  return flask.render_template(
    'stoixismash.html',
    html_class='stoixismash',
    title='Stoixismash',
    description=_(
      'Τα στοιχήματα των Πουρέδων: για ένα δείπνο, ή με δωρεάν μάρκες όσο ο αγώνας είναι live.'
    ),
    me_db=me_db,
    has_euros=slips.can_see(me_db),
    is_out=slips.is_member(me_db) and slips.is_out(me_db),
    way=way,
    ways=[(one, url_of(one)) for one in ways],
    can_put=can_put,
    # What smash.ts asks for: nothing that they are in the middle of turns into something else.
    again=flask.url_for(
      'stoixismash', **flask.request.view_args, **{way: euros if way == EUROS else 1}
    ),
    in_chips=in_chips,
    have=have,
    my_chips=chips.on_page([one for some in my_chips.values() for one in some]),
    on_roster=chips.is_on_roster(me_db),
    table=chips.table() if chips.is_on_roster(me_db) else [],
    waiting=waiting,
    big=big,
    on=on,
    over=over,
    album=album,
    players=players,
    live_db=live_db,
    problem=problem,
    sides=sides,
    euros=euros,
    against=stakes.against(euros, sides[0].percent) if sides else None,
    friends=friends,
    asked=args.get('with'),
    answers_in=club_notify.DEMO_WAIT,
    matches=on_now.get(way, []),
    opponents=bets.opponents(me_db) if way == DINNER else [],
    busy=bets.busy(all_bets, me_db) if way == DINNER else {},
    full=way == DINNER and bets.offers_of(all_bets, me_db.key) >= bets.MAX_OFFERS,
    can_open=live_store.is_member(me_db),
    owner=slips.owner() if chips.is_on_roster(me_db) else None,
  )


def _is_demo(live_db):
  return bool(live_db and live_db.demo)


# The stages of the two kinds in the order of the page. The ones that aren't here are over.
ON_PAGE = ('on', 'asked', 'no', 'agreed', 'open', 'chicken')


def _lists(me_db, every):
  """The bets for euros and for a dinner together: what waits for whoever is looking, the dinners
  on the table, which are the big ones (Lipis, 2026-12-31), the euros on it, the slips that are
  over, and the album of the dinners, the last one first. On the table their own come first and
  the chickens last. The first bet of all is always there, before any other, also when it's
  over."""
  waiting, big, on, over, album = [], [], [], [], []
  for one in every:
    if bets.to_do(one, me_db) if is_dinner(one) else slips.waits_for(one, me_db):
      waiting.append(one)
    elif one.stage in ON_PAGE and not (is_dinner(one) and bets.is_first(one)):
      (big if is_dinner(one) else on).append(one)
    elif one.stage == 'over' or not is_dinner(one):
      (album if is_dinner(one) else over).append(one)

  def place(one):
    mine = me_db and (bets if is_dinner(one) else slips).is_in(one, me_db)
    return one.stage == 'chicken', not mine, ON_PAGE.index(one.stage)

  big.sort(key=place)
  on.sort(key=place)
  big[:0] = [one for one in every if is_dinner(one) and bets.is_first(one) and one not in waiting]
  album.sort(key=lambda shown: shown.now['day'], reverse=True)
  return waiting, big, on, over, album


def _matches_now():
  """[(the two of a match, the favorite first, and the match)] of all that are on."""
  found = []
  for live_db in slips.live_matches():
    players = former.there(live_db.player_keys)
    if all(players):
      sides = slips.sides(live_db, players)
      if sides and sides[1].percent > sides[0].percent:
        players.reverse()
      found.append((players, live_db))
  return found


def court_url(pick_db, other_db, **more):
  """The page with the match of these two on the court, and the first of them picked."""
  first, second = slips.name_of(pick_db), slips.name_of(other_db)
  return flask.url_for('stoixismash', username1=first, username2=second, **more)


app.jinja_env.globals['slip_court'] = court_url


###############################################################################
# The taps
###############################################################################
def _whoever_taps():
  me_db = auth.current_user_db()
  if not slips.is_member(me_db):
    flask.abort(404)
  if not BetForm().validate_on_submit():
    flask.abort(400)
  return me_db


def _go(url, text, category='success'):
  flask.flash(text, category=category)
  return flask.redirect(url)


def _look_again(url=None):
  """What they saw isn't so any more, and it's money: nothing happens before they see it."""
  text = _('Κάτι άλλαξε στο μεταξύ. Ρίξε άλλη μια ματιά στα ποσά.')
  return _go(url or flask.url_for('stoixismash'), text, 'warning')


@app.route('/stoixismash/', methods=['POST'])
@auth.login_required
def stoixismash_new():
  """Money on one of the two, and a friend who has to say yes."""
  me_db, form = _whoever_taps(), flask.request.form
  players = _players(form.get('player1'), form.get('player2'))
  if not players or form.get('pick') not in map(slips.name_of, players):
    return _look_again()
  players.sort(key=lambda player_db: slips.name_of(player_db) != form.get('pick'))
  live_db, euros = slips.live_of(players, demo=True), form.get('euros', type=int) or 0
  is_demo = _is_demo(live_db)
  if live_db and not slips.can_see(me_db, is_demo):
    flask.abort(404)
  all_slips = slips.everything(is_demo)
  problem = slips.problem(all_slips, me_db, players, live_db)
  if problem == slips.HAS:  # a second tap: the slip is there
    return flask.redirect(flask.url_for('stoixismash'))
  if problem in (slips.OFF, slips.SHUT, slips.OUT):
    return _shut()
  who, seen = form.get('with'), form.get('percent', type=int)
  every = slips.friends(all_slips, me_db, live_db)
  free = [user_db for user_db, first in every if not first]
  friend_db = next((user_db for user_db in free if user_db.username == who), None)
  side = None if problem else slips.sides(live_db, players)[0]
  if (
    not side
    or not friend_db
    or not slips.is_same(seen, side.percent)
    or not 1 <= euros <= stakes.most(seen)
  ):
    return _look_again(court_url(*players, euros=euros, **{'with': who}))
  slip_db = slips.start(me_db, friend_db, side._replace(percent=seen), euros, live_db)
  club_notify.queue_slip(slip_db, 'asked')
  text = _('Το κουπόνι έφυγε. Περιμένει ένα ναι: {name}.', name=friend_db.nickname)
  return _go(slip_url(slips.by_id(slip_db.key.id())), text)


@app.route('/stoixismash/chips/', methods=['POST'])
def stoixismash_chips():
  """Free chips on one of the two, against the house: for anybody, and it's on at once."""
  form, me_db = flask.request.form, auth.current_user_db()
  if not BetForm().validate_on_submit():
    flask.abort(400)
  players = _players(form.get('player1'), form.get('player2'))
  back = flask.url_for('stoixismash', chips=1)
  if not players or form.get('pick') not in map(slips.name_of, players):
    return _look_again(back)
  players.sort(key=lambda player_db: slips.name_of(player_db) != form.get('pick'))
  live_db, code = slips.live_of(players, demo=True), guest()
  mine = chips.of(chips.who_is(me_db, code), _is_demo(live_db))
  problem = chips.problem(mine, me_db, players, live_db)
  if problem == slips.HAS:  # a second tap: it's there
    return flask.redirect(back)
  if problem in (slips.OFF, slips.SHUT):
    return _shut(back)
  many, seen = form.get('euros', type=int) or 0, form.get('percent', type=int)
  side = None if problem else slips.sides(live_db, players)[0]
  have = chips.count(me_db, fans.find(me_db), mine)
  if not side or not slips.is_same(seen, side.percent) or not 1 <= many <= have:
    return _look_again(court_url(*players, chips=1, euros=many))
  if not me_db:
    code = code or chips.new_guest()
  who = chips.who_is(me_db, code)[0]
  chips.put(who, side._replace(percent=seen), many, live_db)
  response = _go(back, _('Μπήκαν οι μάρκες. Τώρα μιλάει το γήπεδο.'))
  if not me_db:
    response.set_cookie(
      GUEST_COOKIE,
      _signer().dumps(code),
      max_age=GUEST_DAYS * 24 * 3600,
      httponly=True,
      samesite='Lax',
      secure=flask.request.is_secure,
    )
  return response


def _signer():
  return itsdangerous.URLSafeSerializer(flask.current_app.secret_key, salt=GUEST_COOKIE)


def guest():
  """Whose chips this browser remembers from before an account, or None."""
  try:
    code = _signer().loads(flask.request.cookies.get(GUEST_COOKIE) or '')
  except itsdangerous.BadData:
    return None
  return code if isinstance(code, str) and code else None


def _shut(url=None):
  text = _('Το ταμείο έκλεισε γι’ αυτόν τον αγώνα.')
  return _go(url or flask.url_for('stoixismash'), text, 'warning')


def _one(slip_id):
  me_db = _whoever_taps()
  shown = slips.by_id(slip_id)
  if shown and not slips.can_see(me_db, shown.is_demo):
    flask.abort(404)
  if not shown:
    gone = _('Αυτό το κουπόνι δεν υπάρχει πια.')
    flask.abort(_go(flask.url_for('stoixismash'), gone, 'warning'))
  return me_db, shown


@app.route('/stoixismash/<int:slip_id>/<any(yes, no):said>/', methods=['POST'])
@auth.login_required
def slip_answer(slip_id, said):
  """Whoever was asked is in, or not."""
  me_db, shown = _one(slip_id)
  if not slips.waits_for(shown, me_db):
    return flask.redirect(slip_url(shown))  # a second tap
  seen = None
  if said == 'yes':
    seen = flask.request.form.get('percent', type=int)
    if shown.is_shut or slips.is_out(me_db):
      return _shut()
    if not slips.is_same(seen, shown.percents[0]):
      return _look_again(slip_url(shown))
  slip_db = slips.answer(shown.db.key, me_db, seen)
  if not slip_db:
    return _look_again()
  club_notify.queue_slip(slip_db, said)
  if said == 'no':
    return _go(flask.url_for('stoixismash'), _('Πάσο. Ίσως στο επόμενο.'))
  return _go(slip_url(shown), _('Μέσα! Τώρα μιλάει το γήπεδο.'))


@app.route('/stoixismash/<int:slip_id>/delete/', methods=['POST'])
@auth.login_required
def slip_delete(slip_id):
  """Gone at once, and nobody is told."""
  me_db, shown = _one(slip_id)
  if not slips.can_delete(shown, me_db) or not slips.delete(shown, me_db):
    return _look_again()
  return _go(flask.url_for('stoixismash'), _('Το κουπόνι σβήστηκε.'))
