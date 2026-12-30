"""Stoixismash (slips.py): its page /stoixismash/, with the court where somebody puts money or free
chips (chips.py) on a live match and all the slips, what the other pages show of it, and the
taps. The contract and the control room of its owner are in smash_office.py."""

import collections
import urllib.parse

import flask
from google.appengine.ext import ndb
import itsdangerous

import auth
import bets
import chips
import club_notify
import live_store
import model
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


def show_slips():
  """Whether whoever is looking hears about the money at all."""
  return slips.can_see(auth.current_user_db())


def slip_url(shown, **kwargs):
  """The place of a slip on the page."""
  return flask.url_for('stoixismash', _anchor='slip-%d' % shown.db.key.id(), **kwargs)


def score_text(live_db, players):
  """'6–4 3–2 40–30', the numbers of the first of these two first."""
  text = live_store.score_of(live_db).text() or '0–0'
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
  if slips.can_see(user_db) or user_db and user_db.key in live_db.player_keys:
    return None
  return slips.sides(live_db)


# What the homepage, a live match, a bet and a head-to-head have of it: whoever is looking, the
# two sides of the match to tap (None when they can't put money on it), what waits for their
# answer, and the rest to show.
Table = collections.namedtuple('Table', 'me sides asks shown')


def _table(me_db, all_slips, shown, live_db):
  sides = None
  if live_db:
    players = ndb.get_multi(live_db.player_keys)
    if not slips.problem(all_slips, me_db, players, live_db):
      sides = slips.sides(live_db, players)
  asks = [one for one in shown if slips.waits_for(one, me_db)]
  return Table(me_db, sides, asks, [one for one in shown if one not in asks])


def on_homepage(live_db=None):
  """What is theirs, and the match that is on there."""
  me_db = auth.current_user_db()
  if not slips.can_see(me_db):
    return None
  all_slips = slips.everything()
  return _table(me_db, all_slips, slips.for_home(all_slips, me_db), live_db)


def on_match(first_db, second_db):
  """What these two play now: its sides, and the slips on it that wait or are on."""
  me_db = auth.current_user_db()
  if not slips.can_see(me_db):
    return None
  all_slips, players = slips.everything(), [first_db, second_db]
  shown = [
    one
    for one in slips.seen_by(all_slips, me_db)
    if one.stage in slips.LIVE and {p.key for p in one.players} == {p.key for p in players}
  ]
  return _table(me_db, all_slips, shown, slips.live_of(players))


def bet_between(first_db, second_db):
  """The bet that these two have on, or None."""
  if not bets.can_see(auth.current_user_db()):
    return None
  for bet in bets.everything():
    if bet.stage == 'on' and bets.is_in(bet, first_db) and bets.is_in(bet, second_db):
      return bet
  return None


def whatsapp(shown):
  """Opens the chat with whoever was asked, or WhatsApp to pick it when whoever is looking
  doesn't see their phone. The link is the page with the yes and the no."""
  me_db, friend_db = auth.current_user_db(), shown.friend
  chat = friend_db.whatsapp_url() if me_db.sees_phone_of(friend_db) else ''
  text = 'Stoixismash! %s %s%s' % (push.slip_offer(shown), util.site_root(), slip_url(shown))
  return '%s?text=%s' % (chat or 'https://wa.me/', urllib.parse.quote(text, safe=''))


app.jinja_env.globals.update(
  chips=chips,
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
  chip_sides=chip_sides,
  bet_between=bet_between,
)


###############################################################################
# The page
###############################################################################
def _whoever_looks():
  me_db = auth.current_user_db()
  if not slips.can_see(me_db):
    flask.abort(404)
  return me_db


def _players(*usernames):
  """The two of a match by their usernames, or None."""
  player_dbs = [model.User.get_by('username', name) if name else None for name in usernames]
  if not all(player_dbs) or player_dbs[0].key == player_dbs[1].key:
    return None
  return player_dbs


@app.route('/stoixismash/')
@app.route('/stoixismash/<username1>/<username2>/')
def stoixismash(username1=None, username2=None):
  """The court has the match of the address, with the first of the two picked already, or the
  one that is on now, the favorite first. In the address there may also be the euros and whom
  to ask, or that it's for chips. The page asks for itself again every few seconds
  (site/smash.ts). Whoever isn't a member has only the chips, and sees no euros."""
  me_db, players = auth.current_user_db(), None
  is_member = slips.can_see(me_db)
  if username1:
    players = _players(username1, username2) or flask.abort(404)
  all_slips, matches = slips.everything() if is_member else [], _matches_now()
  my_chips = chips.of(chips.who_is(me_db, guest()))
  in_chips = not is_member or slips.is_out(me_db) or 'chips' in flask.request.args

  def why_not(two, live_db):
    if in_chips:
      return chips.problem(my_chips, me_db, two, live_db)
    return slips.problem(all_slips, me_db, two, live_db)

  if not players and matches:
    ready = [two for two in matches if not why_not(*two)]
    players = (ready or matches)[0][0]
  live_db = slips.live_of(players) if players else None
  problem = why_not(players, live_db) if players else slips.OFF
  sides = None if problem else slips.sides(live_db, players)
  euros = flask.request.args.get('euros', type=int) or (chips.LEAST if in_chips else stakes.START)
  have = chips.count(me_db, my_chips)
  if sides:
    euros = min(max(euros, 1), have if in_chips else stakes.most(sides[0].percent))
  return flask.render_template(
    'stoixismash.html',
    html_class='stoixismash',
    title='Stoixismash',
    me_db=me_db,
    is_member=is_member,
    is_out=is_member and slips.is_out(me_db),
    in_chips=in_chips,
    have=have,
    my_chips=chips.on_page(my_chips),
    on_roster=chips.is_on_roster(me_db),
    table=chips.table() if chips.is_on_roster(me_db) else [],
    runs_it=chips.runs_it(me_db),
    shown=slips.seen_by(all_slips, me_db) if is_member else [],
    players=players,
    live_db=live_db,
    problem=problem,
    sides=sides,
    euros=euros,
    against=stakes.against(euros, sides[0].percent) if sides else None,
    friends=slips.friends(all_slips, me_db, players) if sides and not in_chips else [],
    asked=flask.request.args.get('with'),
    matches=[two for two, _live_db in matches],
    can_open=live_store.is_member(me_db),
    owner=slips.owner() if chips.is_on_roster(me_db) else None,
  )


def _matches_now():
  """[(the two of a match, the favorite first, and the match)] of all that are on."""
  found = []
  for live_db in slips.live_matches():
    players = ndb.get_multi(live_db.player_keys)
    if all(players):
      sides = slips.sides(live_db, players)
      if sides and sides[1].percent > sides[0].percent:
        players.reverse()
      found.append((players, live_db))
  return found


def _court(pick_db, other_db, **more):
  return flask.url_for(
    'stoixismash', username1=pick_db.username, username2=other_db.username, **more
  )


app.jinja_env.globals['slip_court'] = _court


###############################################################################
# The taps
###############################################################################
def _whoever_taps():
  me_db = _whoever_looks()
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
  if not players or form.get('pick') not in [player_db.username for player_db in players]:
    return _look_again()
  players.sort(key=lambda player_db: player_db.username != form.get('pick'))
  all_slips, euros = slips.everything(), form.get('euros', type=int) or 0
  live_db = slips.live_of(players)
  problem = slips.problem(all_slips, me_db, players, live_db)
  if problem == slips.HAS:  # a second tap: the slip is there
    return flask.redirect(flask.url_for('stoixismash'))
  if problem in (slips.OFF, slips.SHUT, slips.OUT):
    return _shut()
  who, seen = form.get('with'), form.get('percent', type=int)
  free = [user_db for user_db, first in slips.friends(all_slips, me_db, players) if not first]
  friend_db = next((user_db for user_db in free if user_db.username == who), None)
  side = None if problem else slips.sides(live_db, players)[0]
  if (
    not side
    or not friend_db
    or not slips.is_same(seen, side.percent)
    or not 1 <= euros <= stakes.most(seen)
  ):
    return _look_again(_court(*players, euros=euros, **{'with': who}))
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
  if not players or form.get('pick') not in [player_db.username for player_db in players]:
    return _look_again(back)
  players.sort(key=lambda player_db: player_db.username != form.get('pick'))
  live_db, code = slips.live_of(players), guest()
  mine = chips.of(chips.who_is(me_db, code))
  problem = chips.problem(mine, me_db, players, live_db)
  if problem == slips.HAS:  # a second tap: it's there
    return flask.redirect(back)
  if problem in (slips.OFF, slips.SHUT):
    return _shut(back)
  many, seen = form.get('euros', type=int) or 0, form.get('percent', type=int)
  side = None if problem else slips.sides(live_db, players)[0]
  if not side or not slips.is_same(seen, side.percent) or not 1 <= many <= chips.count(me_db, mine):
    return _look_again(_court(*players, chips=1, euros=many))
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
